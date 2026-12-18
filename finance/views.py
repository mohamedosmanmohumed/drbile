from django.shortcuts import render, redirect, get_object_or_404, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.http import HttpResponse
from django.contrib import messages
from decimal import Decimal, ROUND_HALF_UP
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.urls import reverse
from ecommerce.models import Product, Accessory, ExchangeRate, AdminContact
from .models import FinanceInvoice, FinanceInvoiceItem, FinanceProductPricing
import json
import os


def _generate_invoice_number():
    today = timezone.now().strftime('%Y%m%d')
    prefix = f"FIN-{today}-"
    last = FinanceInvoice.objects.filter(invoice_number__startswith=prefix).order_by('-invoice_number').first()
    if last and last.invoice_number.startswith(prefix):
        try:
            last_seq = int(last.invoice_number.replace(prefix, ''))
        except ValueError:
            last_seq = 0
    else:
        last_seq = 0
    return f"{prefix}{last_seq + 1:04d}"


@login_required
def vendor_payment_status(request, report_id):
    """Handle payment status for vendors - accessible by vendors and admins"""
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    report = get_object_or_404(OpticalReport, id=report_id)
    
    if request.method == "POST":
        # Update payment status
        report.is_paid = request.POST.get('is_paid') == 'on'
        report.invoice_number = request.POST.get('invoice_number', '')
        report.payment_notes = request.POST.get('payment_notes', '')
        report.save()
        
        if request.user.profile.role == 'VENDOR':
            return redirect('optical_report_list')
        else:  # Admin
            return redirect('optical_report_list')
    
    return render(request, 'medical/vendor_payment_form_with_sidebar.html', {'report': report})

@login_required
def vendor_chat_history(request, report_id):
    """View chat/payment history for a report - accessible by vendors and admins"""
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    report = get_object_or_404(OpticalReport, id=report_id)
    
    return render(request, 'medical/vendor_chat_history_with_sidebar.html', {'report': report})

@login_required
def payment_form(request):
    products = Product.objects.all().order_by('name')
    min_price_map = {
        p.product_id: p.min_selling_price
        for p in FinanceProductPricing.objects.select_related('product')
    }
    
    if request.method == 'POST':
        # Get form data (template field names)
        customer_fullname = (request.POST.get('customer_fullname') or '').strip()
        customer_phone = (request.POST.get('customer_phone') or '').strip()
        payment_method = request.POST.get('payment_method')
        hybrid_details = request.POST.get('hybrid_details', '')
        promise_date_str = request.POST.get('promise_date')
        remark = request.POST.get('remark', '')

        try:
            discount_percent = Decimal(request.POST.get('discount_percent') or '0')
            discount_amount = Decimal(request.POST.get('discount_amount') or '0')
            vat_percent = Decimal(request.POST.get('vat_percent') or '5')
            amount_paid = Decimal(request.POST.get('amount_paid') or '0')
        except Exception as e:
            messages.error(request, f'Invalid number format: {e}')
            return redirect('finance_payment_form')

        # Preferred payload: selected_items JSON from the UI
        selected_items_raw = request.POST.get('selected_items')
        selected_items = None
        if selected_items_raw:
            try:
                selected_items = json.loads(selected_items_raw)
            except Exception as e:
                messages.error(request, f'Invalid selected items payload: {e}')
                return redirect('finance_payment_form')

            if not isinstance(selected_items, list) or not selected_items:
                messages.error(request, 'Please add at least one product')
                return redirect('finance_payment_form')

        # Backward-compatible payload: template arrays
        rows = []
        if not selected_items_raw:
            product_ids = request.POST.getlist('item_product')
            quantities = request.POST.getlist('item_quantity')
            selling_prices = request.POST.getlist('item_price')

            for pid, qty, price in zip(product_ids, quantities, selling_prices):
                if not pid or not qty:
                    continue
                rows.append((pid, qty, price))

            if not rows:
                messages.error(request, 'Please add at least one product')
                return redirect('finance_payment_form')

        # Calculate totals to determine if there's a balance
        subtotal = Decimal('0.00')
        if selected_items_raw:
            for it in selected_items:
                try:
                    qty = int(it.get('quantity') or 0)
                    price = Decimal(str(it.get('price') or '0'))
                    if qty > 0 and price >= 0:
                        subtotal += (price * Decimal(qty))
                except Exception:
                    continue
        else:
            for pid, qty_raw, price_raw in rows:
                if pid and qty_raw:
                    try:
                        selling_price = Decimal(price_raw) if (price_raw not in (None, '')) else Decimal('0')
                        quantity = int(qty_raw)
                        subtotal += selling_price * Decimal(quantity)
                    except:
                        continue
        
        # Calculate discount and VAT to determine total
        discount_percent = Decimal(request.POST.get('discount_percent') or '0')
        discount_amount = Decimal(request.POST.get('discount_amount') or '0')
        vat_percent = Decimal(request.POST.get('vat_percent') or '5')
        amount_paid = Decimal(request.POST.get('amount_paid') or '0')
        
        # Calculate total amount (VAT first, then discount)
        vat_amount = subtotal * (vat_percent / 100)
        total_before_discount = subtotal + vat_amount
        discount = discount_amount if discount_amount > 0 else total_before_discount * (discount_percent / 100)
        total = max(Decimal('0.00'), (total_before_discount - discount))
        amount_due = max(0, total - amount_paid)
        
        # Validate promise date requirement
        if amount_due > 0 and not promise_date_str:
            messages.error(request, 'Promise date is required when there is a balance (partial or pending payment). Please specify when the customer promises to pay the remaining amount.')
            return redirect('finance_payment_form')

        try:
            with transaction.atomic():
                items_data = []
                subtotal = Decimal('0.00')

                if selected_items_raw:
                    product_ids = [int(it.get('id')) for it in selected_items if it.get('type') == 'product' and it.get('id') is not None]
                    accessory_ids = [int(it.get('id')) for it in selected_items if it.get('type') == 'accessory' and it.get('id') is not None]

                    products_by_id = {p.id: p for p in Product.objects.select_for_update().filter(id__in=product_ids)}
                    accessories_by_id = {a.id: a for a in Accessory.objects.select_for_update().filter(id__in=accessory_ids)}

                    for it in selected_items:
                        item_type = it.get('type')
                        item_id = it.get('id')
                        if item_type not in ('product', 'accessory') or item_id is None:
                            raise ValueError(f'Invalid item selected: {item_id}')

                        try:
                            quantity = int(it.get('quantity') or 0)
                        except Exception:
                            raise ValueError('Invalid quantity')

                        if quantity <= 0:
                            raise ValueError('Quantity must be at least 1')

                        if item_type == 'product':
                            obj = products_by_id.get(int(item_id))
                        else:
                            obj = accessories_by_id.get(int(item_id))

                        if not obj:
                            raise ValueError(f'Invalid item selected: {item_id}')

                        # Validate stock
                        if int(obj.stock_quantity) < quantity:
                            raise ValueError(
                                f'{quantity} quantity is not available for "{obj.name}". In stock: {obj.stock_quantity}.'
                            )

                        # Selling price: trust UI price if provided, else fall back to current price
                        try:
                            selling_price = Decimal(str(it.get('price'))) if it.get('price') is not None else obj.price
                        except Exception:
                            selling_price = obj.price

                        line_total = (selling_price * Decimal(quantity)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                        subtotal += line_total
                        items_data.append({
                            'product': obj if item_type == 'product' else None,
                            'accessory': obj if item_type == 'accessory' else None,
                            'quantity': quantity,
                            'selling_price': selling_price.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                            'total': line_total,
                        })
                else:
                    # Legacy array-based payload
                    item_ids = [pid for pid, _, _ in rows]
                    product_ids = []
                    accessory_ids = []

                    all_items = []
                    for item in Product.objects.filter(id__in=item_ids):
                        all_items.append({'id': item.id, 'type': 'product', 'object': item})
                        product_ids.append(item.id)
                    for item in Accessory.objects.filter(id__in=item_ids):
                        all_items.append({'id': item.id, 'type': 'accessory', 'object': item})
                        accessory_ids.append(item.id)

                    items_by_id = {str(item['id']): item for item in all_items}

                    for pid, qty_raw, price_raw in rows:
                        item = items_by_id.get(str(pid))
                        if not item:
                            raise ValueError(f'Invalid item selected: {pid}')

                        try:
                            quantity = int(qty_raw)
                        except Exception:
                            raise ValueError(f'Invalid quantity for {item["object"].name}')

                        if quantity <= 0:
                            raise ValueError(f'Quantity must be at least 1 for {item["object"].name}')

                        if item['object'].stock_quantity < quantity:
                            raise ValueError(
                                f'{quantity} quantity is not available for "{item["object"].name}". In stock: {item["object"].stock_quantity}.'
                            )

                        selling_price = Decimal(price_raw) if (price_raw not in (None, '')) else item['object'].price
                        line_total = (selling_price * Decimal(quantity)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                        subtotal += line_total
                        items_data.append({
                            'product': item['object'] if item['type'] == 'product' else None,
                            'accessory': item['object'] if item['type'] == 'accessory' else None,
                            'quantity': quantity,
                            'selling_price': selling_price.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                            'total': line_total,
                        })

                # Create invoice
                invoice = FinanceInvoice(
                    invoice_number=_generate_invoice_number(),
                    customer_fullname=customer_fullname,
                    customer_phone=customer_phone,
                    payment_method=payment_method,
                    hybrid_details=hybrid_details,
                    promise_date=timezone.datetime.strptime(promise_date_str, '%Y-%m-%d').date() if promise_date_str else None,
                    remark=remark,
                    discount_percent=discount_percent,
                    discount_amount=discount_amount,
                    vat_percent=vat_percent,
                    amount_paid=amount_paid,
                    created_by=request.user,
                )
                invoice.subtotal = subtotal
                invoice.save()

                # Create items
                for item_data in items_data:
                    FinanceInvoiceItem.objects.create(
                        invoice=invoice,
                        product=item_data['product'],
                        accessory=item_data['accessory'],
                        quantity=item_data['quantity'],
                        selling_price=item_data['selling_price'],
                        total=item_data['total'],
                    )

                # Recalc totals from saved items + update invoice
                invoice.recalc_totals()
                invoice.save()

                # Deduct stock after successful save
                for item_data in items_data:
                    if item_data['product']:
                        # Deduct product stock
                        product = item_data['product']
                        product.stock_quantity = max(0, int(product.stock_quantity) - int(item_data['quantity']))
                        product.save(update_fields=['stock_quantity'])
                    elif item_data['accessory']:
                        # Deduct accessory stock
                        accessory = item_data['accessory']
                        accessory.stock_quantity = max(0, int(accessory.stock_quantity) - int(item_data['quantity']))
                        accessory.save(update_fields=['stock_quantity'])

        except Exception as e:
            messages.error(request, str(e))
            return redirect('finance_payment_form')

        messages.success(request, f'Payment {invoice.invoice_number} created successfully!')
        invoice_url = f"{reverse('generate_invoice', args=[invoice.id])}?autoprint=1"
        return redirect(invoice_url)
    
    # Get products and accessories for form
    products = Product.objects.all()
    accessories = Accessory.objects.all()
    items_data = []
    
    # Helper function to extract brand name from product name
    def extract_brand_from_name(product_name, category_name):
        """Extract brand name from product name or return None if no brand found"""
        if not product_name:
            return None
        
        # Common optical brands to look for
        brands = [
            'Ray-Ban', 'Oakley', 'Gucci', 'Prada', 'Versace', 'Carrera', 'Dolce & Gabbana',
            'Bvlgari', 'Tom Ford', 'Persol', 'Oliver Peoples', 'Warby Parker',
            'Coach', 'Kate Spade', 'Michael Kors', 'Armani', 'Burberry',
            'Chanel', 'Dior', 'Fendi', 'Hugo Boss', 'Lacoste', 'Polo',
            'Ralph Lauren', 'Tommy Hilfiger', 'Calvin Klein', 'Marc Jacobs',
            'Police', 'Polaroid', 'Fossil', 'Diesel', 'Guess', 'Nautica',
            'Timberland', 'Swatch', 'Seiko', 'Citizen', 'Casio', 'Tissot'
        ]
        
        product_name_upper = product_name.upper()
        
        # Try to find brand in product name
        for brand in brands:
            if brand.upper() in product_name_upper:
                return brand
        
        # If no brand found, try to extract first word as brand (but exclude common category words)
        words = product_name.split()
        if len(words) > 1:
            first_word = words[0]
            # Exclude common category words
            category_words = ['Sunglasses', 'Glasses', 'Eyeglasses', 'Frames', 'Optical', 'Sun', 'Men', 'Women', 'Unisex', 'Kids']
            if (len(first_word) >= 2 and 
                first_word[0].isupper() and 
                first_word not in category_words and
                not any(cat_word.lower() in first_word.lower() for cat_word in category_words)):
                return first_word
        
        # Return None if no brand found (don't fall back to category)
        return None

    # Add products
    for product in products:
        try:
            pricing = FinanceProductPricing.objects.get(product=product)
            min_price = pricing.min_selling_price
        except FinanceProductPricing.DoesNotExist:
            min_price = Decimal('10.00')  # Default minimum price
        
        # Extract brand name
        brand_name = product.brand_name or extract_brand_from_name(product.name, product.category.name if product.category else None)
        
        # Only include brand if it's a real brand (not None or category)
        final_brand = brand_name if brand_name and brand_name != (product.category.name if product.category else None) else 'Unbranded'
        
        items_data.append({
            'id': product.id,
            'name': product.name,
            'min_price': min_price,
            'current_price': product.price,
            'stock_quantity': product.stock_quantity,
            'type': 'product',
            'category': product.category.name if product.category else '',
            'vendor': product.vendor.username if product.vendor else '',
            'brand': final_brand,
            'model': f'{final_brand[:3].upper()}{product.id:04d}',
            'image_url': product.image_url,
            'thumbnail_image': product.thumbnail_image.url if product.thumbnail_image else None,
        })
    
    # Add accessories
    for accessory in accessories:
        # For accessories, use a default minimum price logic (you may need to adjust this)
        min_price = accessory.price * Decimal('0.5')  # 50% of current price as minimum
        
        items_data.append({
            'id': accessory.id,
            'name': accessory.name,
            'min_price': min_price,
            'current_price': accessory.price,
            'stock_quantity': accessory.stock_quantity,
            'type': 'accessory',
            'accessory_type': accessory.get_accessory_type_display_label(),
            'vendor': accessory.vendor.username if accessory.vendor else '',
            'brand': accessory.get_accessory_type_display(),
            'model': f'{accessory.get_accessory_type_display()[:3].upper()}{accessory.id:04d}',
            'image_url': accessory.image_url,
            'thumbnail_image': accessory.thumbnail_image.url if accessory.thumbnail_image else None,
        })
    
    # Get exchange rate
    try:
        exchange_rate = ExchangeRate.objects.filter(from_currency='USD', to_currency='SLSH').first()
        current_rate = exchange_rate.rate if exchange_rate else Decimal('8500.00')
    except:
        current_rate = Decimal('8500.00')  # Default fallback
    
    context = {
        'invoice_number': _generate_invoice_number(),
        'items': items_data,  # Changed from 'products' to 'items'
        'today': timezone.now().date(),
        'exchange_rate': current_rate,
    }
    return render(request, 'finance/payment_form.html', context)


@login_required
def payment_list(request):
    # Admin-only payment list (can include edit/delete actions)
    user_role = getattr(request.user.profile, 'role', None) if hasattr(request.user, 'profile') else None
    print(f"DEBUG: payment_list - User: {request.user.username}, Role: {user_role}, IsSuperuser: {request.user.is_superuser}, IsStaff: {request.user.is_staff}")
    
    if not (request.user.is_superuser or request.user.is_staff or user_role == 'ADMIN'):
        print(f"DEBUG: Redirecting to vendor payment list - user is not admin")
        return redirect('finance_vendor_payment_list')
    
    print(f"DEBUG: Showing admin payment list to user {request.user.username}")
    invoices = FinanceInvoice.objects.all().order_by('-created_at')
    
    # Apply filters
    search_query = request.GET.get('search', '')
    payment_method = request.GET.get('payment_method', '')
    status_filter = request.GET.get('status', '')
    date_range = request.GET.get('date_range', '')
    
    # Search filter
    if search_query:
        invoices = invoices.filter(
            Q(invoice_number__icontains=search_query) |
            Q(customer_fullname__icontains=search_query) |
            Q(customer_phone__icontains=search_query)
        )
    
    # Payment method filter
    if payment_method:
        invoices = invoices.filter(payment_method=payment_method)
    
    # Status filter
    if status_filter:
        invoices = invoices.filter(status=status_filter)
    
    # Date range filter
    if date_range:
        today = timezone.now().date()
        if date_range == 'today':
            invoices = invoices.filter(payment_date=today)
        elif date_range == 'week':
            week_start = today - timezone.timedelta(days=today.weekday())
            invoices = invoices.filter(payment_date__gte=week_start)
        elif date_range == 'month':
            invoices = invoices.filter(payment_date__year=today.year, payment_date__month=today.month)
        elif date_range == 'year':
            invoices = invoices.filter(payment_date__year=today.year)
    
    # Calculate totals - use the filtered invoices
    totals = invoices.aggregate(
        total_revenue=Sum('total'),
        total_paid=Sum('amount_paid'),
        total_due=Sum('amount_due'),
    )

    context = {
        'invoices': invoices,
        'total_revenue': totals['total_revenue'] or Decimal('0'),
        'total_paid': totals['total_paid'] or Decimal('0'),
        'total_due': totals['total_due'] or Decimal('0'),
    }
    return render(request, 'finance/payment_list.html', context)


@login_required
def edit_payment(request, payment_id):
    # Admin-only edit payment
    user_role = getattr(request.user.profile, 'role', None) if hasattr(request.user, 'profile') else None
    if not (request.user.is_superuser or request.user.is_staff or user_role == 'ADMIN'):
        return redirect('finance_payment_list')
    
    invoice = get_object_or_404(FinanceInvoice, id=payment_id)
    
    if request.method == 'POST':
        form_data = request.POST
        invoice.customer_fullname = form_data.get('customer_fullname', invoice.customer_fullname)
        invoice.customer_phone = form_data.get('customer_phone', invoice.customer_phone)
        invoice.payment_method = form_data.get('payment_method', invoice.payment_method)
        invoice.hybrid_details = form_data.get('hybrid_details', invoice.hybrid_details)
        invoice.remark = form_data.get('remark', invoice.remark)
        
        # Update date fields
        promise_date_str = form_data.get('promise_date')
        if promise_date_str:
            try:
                invoice.promise_date = timezone.datetime.strptime(promise_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass  # Keep existing date if invalid
        
        # Update financial fields
        try:
            discount_percent = form_data.get('discount_percent', '0')
            discount_amount = form_data.get('discount_amount', '0')
            vat_percent = form_data.get('vat_percent', '5')
            amount_paid = form_data.get('amount_paid', '0')
            
            # Convert to Decimal with proper error handling
            invoice.discount_percent = Decimal(discount_percent or '0')
            invoice.discount_amount = Decimal(discount_amount or '0')
            invoice.vat_percent = Decimal(vat_percent or '5')
            invoice.amount_paid = Decimal(amount_paid or '0')
        except (ValueError, TypeError) as e:
            messages.error(request, f'Invalid number format: {e}')
            return redirect('finance_payment_list')
        
        # Recalculate totals based on existing invoice items to check balance
        invoice.recalc_totals()
        
        # Validate promise date requirement
        if invoice.amount_due > 0 and not promise_date_str:
            messages.error(request, 'Promise date is required when there is a balance (partial or pending payment). Please specify when the customer promises to pay the remaining amount.')
            return redirect('finance_payment_list')
        
        # Update promise date if provided
        if promise_date_str:
            try:
                invoice.promise_date = timezone.datetime.strptime(promise_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass  # Keep existing date if invalid
        
        # Save the invoice
        invoice.save()
        messages.success(request, f'Payment {invoice.invoice_number} updated successfully!')
        return redirect('finance_payment_list')
    
    # Get products for form (same as create payment)
    products = Product.objects.all()
    products_data = []
    for product in products:
        try:
            pricing = FinanceProductPricing.objects.get(product=product)
            min_price = pricing.min_selling_price
        except FinanceProductPricing.DoesNotExist:
            min_price = Decimal('10.00')  # Default minimum price
        
        products_data.append({
            'id': product.id,
            'name': product.name,
            'min_price': min_price,
            'current_price': product.price
        })
    
    # Get exchange rate
    try:
        exchange_rate = ExchangeRate.objects.filter(from_currency='USD', to_currency='SLSH').first()
        current_rate = exchange_rate.rate if exchange_rate else Decimal('8500.00')
    except:
        current_rate = Decimal('8500.00')  # Default fallback
    
    context = {
        'invoice': invoice,
        'today': timezone.now().date(),
        'subtotal': invoice.subtotal,  # Add subtotal for JavaScript calculations
        'products': products_data,
        'exchange_rate': current_rate,
    }
    return render(request, 'finance/edit_payment.html', context)


@login_required
def delete_payment(request, payment_id):
    # Admin-only delete payment
    user_role = getattr(request.user.profile, 'role', None) if hasattr(request.user, 'profile') else None
    if not (request.user.is_superuser or request.user.is_staff or user_role == 'ADMIN'):
        return redirect('finance_payment_list')
    
    invoice = get_object_or_404(FinanceInvoice, id=payment_id)
    
    if request.method == 'POST':
        invoice_number = invoice.invoice_number
        invoice.delete()
        messages.success(request, f'Payment {invoice_number} deleted successfully!')
        return redirect('finance_payment_list')
    
    context = {
        'invoice': invoice,
    }
    return render(request, 'finance/delete_payment.html', context)


@login_required
def vendor_payment_list(request):
    # Vendor payment list (read-only; no edit/delete)
    print(f"DEBUG: vendor_payment_list - User: {request.user.username}, showing vendor payment list")
    invoices = FinanceInvoice.objects.all().order_by('-created_at')
    
    # Apply filters
    search_query = request.GET.get('search', '')
    payment_method = request.GET.get('payment_method', '')
    status_filter = request.GET.get('status', '')
    date_range = request.GET.get('date_range', '')
    
    # Search filter
    if search_query:
        invoices = invoices.filter(
            Q(invoice_number__icontains=search_query) |
            Q(customer_fullname__icontains=search_query) |
            Q(customer_phone__icontains=search_query)
        )
    
    # Payment method filter
    if payment_method:
        invoices = invoices.filter(payment_method=payment_method)
    
    # Status filter
    if status_filter:
        invoices = invoices.filter(status=status_filter)
    
    # Date range filter
    if date_range:
        today = timezone.now().date()
        if date_range == 'today':
            invoices = invoices.filter(payment_date=today)
        elif date_range == 'week':
            week_start = today - timezone.timedelta(days=today.weekday())
            invoices = invoices.filter(payment_date__gte=week_start)
        elif date_range == 'month':
            invoices = invoices.filter(payment_date__year=today.year, payment_date__month=today.month)
        elif date_range == 'year':
            invoices = invoices.filter(payment_date__year=today.year)

    # Calculate totals - use the filtered invoices
    totals = invoices.aggregate(
        total_revenue=Sum('total'),
        total_paid=Sum('amount_paid'),
        total_due=Sum('amount_due'),
    )

    context = {
        'invoices': invoices,
        'total_revenue': totals['total_revenue'] or Decimal('0'),
        'total_paid': totals['total_paid'] or Decimal('0'),
        'total_due': totals['total_due'] or Decimal('0'),
    }
    return render(request, 'finance/vendor_payment_list.html', context)


@login_required
def vendor_sales(request):
    """View for vendors to see their own sales"""
    if not request.user.is_authenticated:
        return redirect('login')
    
    # Get all invoices created by this user
    invoices = FinanceInvoice.objects.filter(created_by=request.user).order_by('-created_at')
    
    # Calculate totals for this vendor
    total_sales = invoices.aggregate(
        total=Sum('total'),
        count=Count('id')
    )
    
    # Get sales by product for this vendor
    product_sales = FinanceInvoiceItem.objects.filter(
        invoice__created_by=request.user
    ).values('product__name').annotate(
        total_quantity=Sum('quantity'),
        total_amount=Sum('total')
    ).order_by('-total_amount')
    
    context = {
        'invoices': invoices,
        'total_sales': total_sales['total'] or Decimal('0'),
        'total_count': total_sales['count'] or 0,
        'product_sales': product_sales,
    }
    return render(request, 'finance/vendor_sales.html', context)


@login_required
def admin_sales_report(request):
    """Admin view to see all vendor sales"""
    user_role = getattr(request.user.profile, 'role', None) if hasattr(request.user, 'profile') else None
    if not (request.user.is_superuser and not request.user.is_staff or user_role == 'ADMIN'):
        return redirect('finance_payment_list')
    
    # Get all users who have created invoices
    vendors = User.objects.filter(
        financeinvoice__isnull=False
    ).distinct().annotate(
        total_sales=Sum('financeinvoice__total'),
        invoice_count=Count('financeinvoice')
    ).order_by('-total_sales')
    
    # Get detailed sales by vendor
    vendor_details = []
    for vendor in vendors:
        vendor_invoices = FinanceInvoice.objects.filter(created_by=vendor)
        vendor_products = FinanceInvoiceItem.objects.filter(
            invoice__created_by=vendor
        ).values('product__name').annotate(
            total_quantity=Sum('quantity'),
            total_amount=Sum('total')
        ).order_by('-total_amount')[:5]  # Top 5 products per vendor

        total_sales = vendor_invoices.aggregate(total=Sum('total'))['total'] or Decimal('0')
        invoice_count = vendor_invoices.count()
        avg_per_invoice = (total_sales / invoice_count) if invoice_count else Decimal('0')

        vendor_details.append({
            'vendor': vendor,
            'invoices': vendor_invoices,
            'total_sales': total_sales,
            'invoice_count': invoice_count,
            'avg_per_invoice': avg_per_invoice,
            'top_products': list(vendor_products),
        })

    # Global aggregates for summary cards
    total_revenue = sum((v['total_sales'] or Decimal('0')) for v in vendor_details)
    total_invoices = sum((v['invoice_count'] or 0) for v in vendor_details)
    vendor_count = vendors.count()
    avg_per_vendor = (total_revenue / vendor_count) if vendor_count else Decimal('0')

    # Recent invoices list
    recent_invoices = FinanceInvoice.objects.select_related('created_by').order_by('-payment_date')[:50]

    context = {
        'vendor_details': vendor_details,
        'vendors': vendors,
        'total_revenue': total_revenue,
        'total_invoices': total_invoices,
        'avg_per_vendor': avg_per_vendor,
        'recent_invoices': recent_invoices,
    }
    return render(request, 'finance/admin_sales_report.html', context)


@login_required
def generate_invoice(request, invoice_id):
    invoice = get_object_or_404(FinanceInvoice, id=invoice_id)
    items = FinanceInvoiceItem.objects.filter(invoice=invoice).select_related('product', 'accessory')
    
    # Calculate totals
    subtotal = sum(item.total for item in items)
    discount_amount = invoice.discount_amount or Decimal('0')
    vat_amount = invoice.vat_amount or Decimal('0')
    total = invoice.total
    
    # Get exchange rate
    try:
        exchange_rate = ExchangeRate.objects.filter(from_currency='USD', to_currency='SLSH').first()
        current_rate = exchange_rate.rate if exchange_rate else Decimal('8500.00')
    except:
        current_rate = Decimal('8500.00')  # Default fallback
    
    # Format SLSH amount with commas
    total_slsh = total * current_rate
    total_slsh_formatted = "{:,}".format(int(total_slsh))
    
    # Get active admin contacts
    admin_contacts = AdminContact.objects.filter(is_active=True).order_by('name')
    
    context = {
        'invoice': invoice,
        'items': items,
        'subtotal': subtotal,
        'discount_amount': discount_amount,
        'vat_amount': vat_amount,
        'total': total,
        'exchange_rate': current_rate,
        'total_slsh': total_slsh,
        'total_slsh_formatted': total_slsh_formatted,
        'company_name': 'Dr. Bile Optical',
        'company_address': 'Hadhwanaag Mall',
        'company_phone': '+252 61 2345678',
        'company_phone2': '+252 68 8765432',
        'admin_contacts': admin_contacts,
        'logo_path': os.path.join('static', 'logo.png'),
    }
    
    html_content = render(request, 'finance/invoice_pdf.html', context).content
    
    # For now, return as HTML (you can add PDF generation later)
    response = HttpResponse(html_content, content_type='text/html')
    response['Content-Disposition'] = f'inline; filename="invoice_{invoice.invoice_number}.html"'
    return response
