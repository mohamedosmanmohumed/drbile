from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Sum, Count, Avg, F, Q, Value, DecimalField, IntegerField, ExpressionWrapper
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponse
from datetime import date, timedelta, datetime
from django.core.files.storage import default_storage
from django.urls import reverse
from django.utils import timezone
from django.db import transaction
from decimal import Decimal
import random
import json
import os
from .models import Category, Product, Cart, CartItem, Order, OrderItem, ProductLike, ProductView, ProductImage, Country, ExchangeRate, PaymentMethod, AdminContact, OrderVerification, ProductAcceptance, VendorCommission, Accessory, AccessoryImage, Profile
from .forms import AuthenticationForm, UserCreationForm, AdminContactForm, ExchangeRateForm, PaymentMethodForm, OrderVerificationForm, ProductAcceptanceForm
from .admin_utils import export_all_data, import_all_data
import uuid
import csv
import django
from django.utils import timezone

@csrf_exempt
def newsletter_subscribe(request):
    """Handle newsletter subscription"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            email = data.get('email')
            
            if email:
                # In a real implementation, you would save this to a database
                # For now, just return success
                return JsonResponse({'success': True, 'message': f'Successfully subscribed with {email}'})
            else:
                return JsonResponse({'success': False, 'error': 'Email is required'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})

def unisex_collection(request):
    """Unisex collection page"""
    products = Product.objects.filter(is_active=True, gender='UNISEX').order_by('-created_at')
    return render(request, 'ecommerce/unisex_collection.html', {'products': products})

def mens_collection(request):
    """Men's collection page"""
    products = Product.objects.filter(is_active=True, gender__in=['MEN', 'UNISEX']).order_by('-created_at')
    return render(request, 'ecommerce/mens_collection.html', {'products': products})

def womens_collection(request):
    """Women's collection page"""
    products = Product.objects.filter(is_active=True, gender__in=['WOMEN', 'UNISEX']).order_by('-created_at')
    return render(request, 'ecommerce/womens_collection.html', {'products': products})

def accessories_collection(request):
    """Accessories collection page"""
    accessories = Accessory.objects.filter(is_active=True).order_by('-created_at')
    return render(request, 'ecommerce/accessories_collection.html', {'products': accessories})

def lab_services_collection(request):
    """Lab services collection page"""
    # Filter products that are lab services
    lab_services = Product.objects.filter(is_active=True, category__name__icontains='lab').order_by('-created_at')
    return render(request, 'ecommerce/lab_services_collection.html', {'products': lab_services})

def contact_page(request):
    """Public contact page showing admin contacts"""
    admin_contacts = AdminContact.objects.filter(is_active=True).order_by('name')
    return render(request, 'ecommerce/contact_page.html', {'contacts': admin_contacts})

def index(request):
    category_filter = request.GET.get('category', '')
    collection_filter = request.GET.get('collection', '')
    
    products = Product.objects.filter(is_active=True).order_by('-created_at')
    accessories = Accessory.objects.filter(is_active=True).order_by('-created_at')
    
    # Filter by category if specified
    if category_filter:
        if category_filter.lower() == 'men':
            products = products.filter(gender='MEN')
        elif category_filter.lower() == 'women':
            products = products.filter(gender='WOMEN')
        else:
            products = products.filter(category__name__icontains=category_filter)
            # Also filter accessories by type if it matches
            accessories = accessories.filter(accessory_type__icontains=category_filter)
    
    # Filter by collection if specified (this would need to be implemented in the model)
    if collection_filter:
        # For now, we'll just return all products for collections
        # In a real implementation, you'd have a collection field in the Product model
        pass
    
    return render(request, 'ecommerce/index.html', {'products': products, 'accessories': accessories})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect('dashboard_redirect')
    else:
        form = AuthenticationForm()
    return render(request, 'ecommerce/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('index')

@login_required
def dashboard_redirect(request):
    if request.user.profile.role == 'ADMIN':
        return redirect('admin_dashboard')
    else:
        return redirect('vendor_dashboard')

@login_required
def admin_dashboard(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    # Import finance models here to avoid circular import
    from finance.models import FinanceInvoice, FinanceInvoiceItem
    
    vendors = User.objects.filter(profile__role='VENDOR')
    categories = Category.objects.all()
    products = Product.objects.all()
    
    # Analytics data
    most_viewed_products = Product.objects.order_by('-views')[:5]
    most_liked_products = Product.objects.order_by('-likes')[:5]
    most_viewed_products = Product.objects.filter(views__gt=0).order_by('-views')[:5]
    most_liked_products = Product.objects.filter(likes__gt=0).order_by('-likes')[:5]
    recent_orders = Order.objects.order_by('-created_at')[:10]
    
    # Statistics
    total_products = products.count()
    total_vendors = vendors.count()
    total_orders = Order.objects.count()
    
    # Use verified ecommerce orders (verification flag or verified lifecycle status)
    verified_statuses = ['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']
    verified_orders = Order.objects.filter(
        Q(verification__is_verified=True) | Q(status__in=verified_statuses)
    ).distinct()
    finance_invoices = FinanceInvoice.objects.filter(items__isnull=False).distinct()
    
    # E-commerce revenue from verified orders
    ecommerce_revenue = verified_orders.aggregate(
        total=Sum('total_amount')
    )['total'] or 0
    
    # Finance revenue from payment form records (paid amount only)
    finance_revenue = finance_invoices.aggregate(
        total=Sum('amount_paid')
    )['total'] or 0
    
    # Total revenue from both sources
    total_revenue = ecommerce_revenue + finance_revenue
    
    # E-commerce units sold
    ecommerce_sold_units = OrderItem.objects.filter(
        order__in=verified_orders
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Finance invoice units sold
    finance_sold_units = FinanceInvoiceItem.objects.filter(
        invoice__in=finance_invoices
    ).aggregate(
        total=Sum('quantity')
    )['total'] or 0
    
    # Total units sold from both sources
    total_sold_units = ecommerce_sold_units + finance_sold_units
    
    # Calculate total cost of in-stock products and accessories
    total_stock_cost = 0
    active_products = Product.objects.filter(is_active=True, stock_quantity__gt=0)
    active_accessories = Accessory.objects.filter(is_active=True, stock_quantity__gt=0)
    
    for product in active_products:
        if product.cost_price:
            total_stock_cost += product.cost_price * product.stock_quantity
    
    for accessory in active_accessories:
        if accessory.cost_price:
            total_stock_cost += accessory.cost_price * accessory.stock_quantity
    
    # Calculate profit from sold items (TR - TC)
    # E-commerce profit
    ecommerce_total_cost = 0
    ecommerce_order_items = OrderItem.objects.filter(order__in=verified_orders)
    for item in ecommerce_order_items:
        if item.product and item.product.cost_price:
            ecommerce_total_cost += item.product.cost_price * item.quantity
        elif item.accessory and item.accessory.cost_price:
            ecommerce_total_cost += item.accessory.cost_price * item.quantity
    
    ecommerce_profit = ecommerce_revenue - ecommerce_total_cost
    
    # Finance invoice profit
    finance_total_cost = 0
    finance_invoice_items = FinanceInvoiceItem.objects.filter(invoice__in=finance_invoices)
    for item in finance_invoice_items:
        if item.product and item.product.cost_price:
            finance_total_cost += item.product.cost_price * item.quantity
        elif item.accessory and item.accessory.cost_price:
            finance_total_cost += item.accessory.cost_price * item.quantity
    
    finance_profit = finance_revenue - finance_total_cost
    
    # Total profit
    total_profit = ecommerce_profit + finance_profit
    
    # Calculate profit margins
    ecommerce_margin = 0
    finance_margin = 0
    if ecommerce_revenue > 0:
        ecommerce_margin = (ecommerce_profit / ecommerce_revenue) * 100
    if finance_revenue > 0:
        finance_margin = (finance_profit / finance_revenue) * 100
    
    # Get date filter from request
    date_filter = request.GET.get('date_filter', 'all')
    total_cogs = float(ecommerce_total_cost + finance_total_cost)
    profit_data = {
        'total_profit': float(total_profit),
        'ecommerce_profit': float(ecommerce_profit),
        'finance_profit': float(finance_profit),
        'ecommerce_margin': float(ecommerce_margin),
        'finance_margin': float(finance_margin),
        'filtered_revenue': float(total_revenue),
        'filtered_cost': total_cogs,
        'filtered_ecommerce_revenue': float(ecommerce_revenue),
        'filtered_finance_revenue': float(finance_revenue),
        'filtered_ecommerce_cost': float(ecommerce_total_cost),
        'filtered_finance_cost': float(finance_total_cost),
    }
    
    if date_filter != 'all':
        from datetime import timedelta
        from datetime import datetime
        today = date.today()
        
        if date_filter == 'today':
            start_date = today
            end_date = today
        elif date_filter == 'week':
            start_date = today - timedelta(days=7)
            end_date = today
        elif date_filter == 'month':
            start_date = today - timedelta(days=30)
            end_date = today
        elif date_filter == 'year':
            start_date = today - timedelta(days=365)
            end_date = today
        elif date_filter == 'custom':
            # Handle custom date range
            start_date_str = request.GET.get('start_date')
            end_date_str = request.GET.get('end_date')
            
            if start_date_str and end_date_str:
                try:
                    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
                    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
                except ValueError:
                    # Invalid date format, default to today
                    start_date = today
                    end_date = today
            else:
                # Missing dates, default to today
                start_date = today
                end_date = today
        else:
            start_date = None
            end_date = None
        
        if start_date and end_date:
            # Filter e-commerce orders by date
            filtered_orders = verified_orders.filter(created_at__date__range=[start_date, end_date])
            filtered_revenue = filtered_orders.aggregate(total=Sum('total_amount'))['total'] or 0
            
            filtered_cost = 0
            filtered_items = OrderItem.objects.filter(order__in=filtered_orders)
            for item in filtered_items:
                if item.product and item.product.cost_price:
                    filtered_cost += item.product.cost_price * item.quantity
                elif item.accessory and item.accessory.cost_price:
                    filtered_cost += item.accessory.cost_price * item.quantity
            
            filtered_profit = filtered_revenue - filtered_cost
            
            # Filter finance invoices by date
            filtered_invoices = finance_invoices.filter(payment_date__date__range=[start_date, end_date])
            filtered_finance_revenue = filtered_invoices.aggregate(total=Sum('amount_paid'))['total'] or 0
            
            filtered_finance_cost = 0
            filtered_finance_items = FinanceInvoiceItem.objects.filter(invoice__in=filtered_invoices)
            for item in filtered_finance_items:
                if item.product and item.product.cost_price:
                    filtered_finance_cost += item.product.cost_price * item.quantity
                elif item.accessory and item.accessory.cost_price:
                    filtered_finance_cost += item.accessory.cost_price * item.quantity
            
            filtered_finance_profit = filtered_finance_revenue - filtered_finance_cost
            
            # Calculate filtered profit margins
            filtered_ecommerce_margin = 0
            filtered_finance_margin = 0
            if (filtered_revenue + filtered_finance_revenue) > 0:
                filtered_ecommerce_margin = (filtered_profit / (filtered_revenue + filtered_finance_revenue)) * 100
                filtered_finance_margin = (filtered_finance_profit / (filtered_revenue + filtered_finance_revenue)) * 100
            
            profit_data = {
                'total_profit': float(filtered_profit + filtered_finance_profit),
                'ecommerce_profit': float(filtered_profit),
                'finance_profit': float(filtered_finance_profit),
                'filtered_revenue': float(filtered_revenue + filtered_finance_revenue),
                'filtered_cost': float(filtered_cost + filtered_finance_cost),
                'ecommerce_margin': float(filtered_ecommerce_margin),
                'finance_margin': float(filtered_finance_margin),
                'filtered_ecommerce_revenue': float(filtered_revenue),
                'filtered_finance_revenue': float(filtered_finance_revenue),
                'filtered_ecommerce_cost': float(filtered_cost),
                'filtered_finance_cost': float(filtered_finance_cost),
            }
    
    total_sold_products = OrderItem.objects.filter(
        order__in=verified_orders
    ).values('product').distinct().count()
    
    pending_verifications = OrderVerification.objects.filter(
        is_verified=False,
        order__status='PENDING_VERIFICATION'
    ).select_related('order').order_by('-created_at')[:5]
    pending_verifications_count = OrderVerification.objects.filter(
        is_verified=False,
        order__status='PENDING_VERIFICATION'
    ).count()
    
    # Optical Report Reminders
    from medical.models import OpticalReport
    today = date.today()
    
    # Get reports with reminder dates
    all_reports = OpticalReport.objects.filter(reminder_date__isnull=False)
    
    # Calculate days until reminder for each report
    upcoming_reports = []
    overdue_reports = []
    
    for report in all_reports:
        days_until = (report.reminder_date - today).days
        report.days_until = days_until
        
        if days_until < 0:
            overdue_reports.append(report)
        elif days_until <= 30:  # Show reminders within next 30 days
            upcoming_reports.append(report)
    
    # Sort by urgency (closest dates first)
    upcoming_reports.sort(key=lambda x: x.days_until)
    overdue_reports.sort(key=lambda x: x.days_until, reverse=True)
    
    # Limit to top 5 for dashboard display
    upcoming_reminders = upcoming_reports[:5]
    overdue_reminders = overdue_reports[:3]
    
    # Payment Reminders
    from finance.models import FinanceInvoice
    
    # Get all unpaid invoices with promise dates
    unpaid_invoices = FinanceInvoice.objects.filter(
        status__in=['PENDING', 'PARTIAL'],
        promise_date__isnull=False
    ).order_by('promise_date')
    
    # Calculate payment categories
    overdue_payments = []
    due_today_payments = []
    upcoming_payments = []
    
    for invoice in unpaid_invoices:
        if invoice.amount_due > 0:  # Only include if there's actually money owed
            days_until = (invoice.promise_date - today).days
            invoice.days_until = days_until
            
            if days_until < 0:
                invoice.days_overdue = abs(days_until)
                overdue_payments.append(invoice)
            elif days_until == 0:
                due_today_payments.append(invoice)
            elif days_until <= 7:  # Show upcoming payments within next 7 days
                upcoming_payments.append(invoice)
    
    # Sort by urgency
    overdue_payments.sort(key=lambda x: x.days_overdue, reverse=True)
    due_today_payments.sort(key=lambda x: x.amount_due, reverse=True)
    upcoming_payments.sort(key=lambda x: x.days_until)
    
    # Limit for dashboard display
    overdue_payments = overdue_payments[:5]
    due_today_payments = due_today_payments[:5]
    upcoming_payments = upcoming_payments[:5]
    
    # Calculate summary statistics (after limiting for display)
    payment_summary = {
        'overdue_count': len(overdue_payments),
        'due_today_count': len(due_today_payments),
        'upcoming_count': len(upcoming_payments),
        'total_receivable': sum(inv.amount_due for inv in overdue_payments + due_today_payments + upcoming_payments)
    }
    
    return render(request, 'ecommerce/admin_dashboard.html', {
        'user': request.user,
        'vendors': vendors,
        'categories': categories,
        'products': products,
        'most_viewed_products': most_viewed_products,
        'most_liked_products': most_liked_products,
        'recent_orders': recent_orders,
        'total_products': total_products,
        'total_vendors': total_vendors,
        'total_orders': total_orders,
        'total_revenue': float(total_revenue),
        'ecommerce_revenue': float(ecommerce_revenue),
        'finance_revenue': float(finance_revenue),
        'total_sold_units': total_sold_units,
        'total_sold_products': total_sold_products,
        'total_stock_cost': float(total_stock_cost),
        'total_profit': float(profit_data['total_profit']),
        'ecommerce_profit': float(profit_data['ecommerce_profit']),
        'finance_profit': float(profit_data['finance_profit']),
        'ecommerce_margin': ecommerce_margin,
        'finance_margin': finance_margin,
        'date_filter': date_filter,
        'profit_data': profit_data,
        'pending_verifications': pending_verifications,
        'pending_verifications_count': pending_verifications_count,
        'upcoming_reminders': upcoming_reminders,
        'overdue_reminders': overdue_reminders,
        'overdue_payments': overdue_payments,
        'due_today_payments': due_today_payments,
        'upcoming_payments': upcoming_payments,
        'payment_summary': payment_summary
    })

@login_required
def vendor_dashboard(request):
    if request.user.profile.role != 'VENDOR':
        return redirect('dashboard_redirect')
    
    products = Product.objects.filter(vendor=request.user)
    categories = Category.objects.filter(products__vendor=request.user).distinct()
    
    # Items verified by admin and waiting for vendor acceptance
    pending_acceptances_count = ProductAcceptance.objects.filter(
        vendor=request.user,
        is_accepted=False
    ).count()
    
    # ALL orders confirmed by customer but waiting for verification (not just vendor's)
    awaiting_verification_count = Order.objects.filter(
        status='PENDING_VERIFICATION'
    ).distinct().count()
    
    # Calculate vendor-specific sold stats (only for verified/completed orders)
    vendor_verified_items = OrderItem.objects.filter(
        Q(product__vendor=request.user) | Q(accessory__vendor=request.user),
        order__status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']
    )
    
    vendor_sold_units = vendor_verified_items.aggregate(total=Sum('quantity'))['total'] or 0
    
    # Calculate earnings from these sold items
    # Note: We sum up the product price * quantity for the items belonging to this vendor
    vendor_earnings = sum(item.get_total_price() for item in vendor_verified_items)
    
    # Calculate commission stats
    vendor_commissions = VendorCommission.objects.filter(vendor=request.user)
    pending_commissions = vendor_commissions.filter(status='PENDING')
    approved_commissions = vendor_commissions.filter(status='APPROVED')
    paid_commissions = vendor_commissions.filter(status='PAID')
    
    total_commission_earned = paid_commissions.aggregate(total=Sum('amount'))['total'] or 0
    pending_commission_amount = pending_commissions.aggregate(total=Sum('amount'))['total'] or 0
    approved_commission_amount = approved_commissions.aggregate(total=Sum('amount'))['total'] or 0
    
    # Customer Insights for Vendor
    customer_insights = OrderItem.objects.filter(
        product__vendor=request.user,
        order__status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'COMPLETED']
    ).values('order__contact_email', 'order__guest_fullname').annotate(
        order_count=Count('order', distinct=True),
        total_spent=Sum(F('quantity') * F('price')),
        avg_spend=Avg(F('quantity') * F('price'))
    ).order_by('-total_spent')[:10]
    
    for cin in customer_insights:
        if cin['order_count'] >= 3:
            cin['badge'] = 'Loyal'
            cin['badge_class'] = 'bg-blue-100 text-blue-700'
        elif cin['order_count'] == 1:
            cin['badge'] = 'New'
            cin['badge_class'] = 'bg-slate-100 text-slate-600'
        else:
            cin['badge'] = 'Regular'
            cin['badge_class'] = 'bg-indigo-100 text-indigo-600'
            
        if cin['avg_spend'] >= 100 or cin['total_spent'] >= 250:
            cin['is_whale'] = True

    # Payment Reminders for Vendor
    from finance.models import FinanceInvoice
    today = date.today()
    
    # Get all unpaid invoices with promise dates (vendor sees all payments)
    unpaid_invoices = FinanceInvoice.objects.filter(
        status__in=['PENDING', 'PARTIAL'],
        promise_date__isnull=False
    ).order_by('promise_date')
    
    # Calculate payment categories
    overdue_payments = []
    due_today_payments = []
    upcoming_payments = []
    
    for invoice in unpaid_invoices:
        if invoice.amount_due > 0:  # Only include if there's actually money owed
            days_until = (invoice.promise_date - today).days
            invoice.days_until = days_until
            
            if days_until < 0:
                invoice.days_overdue = abs(days_until)
                overdue_payments.append(invoice)
            elif days_until == 0:
                due_today_payments.append(invoice)
            elif days_until <= 7:  # Show upcoming payments within next 7 days
                upcoming_payments.append(invoice)
    
    # Sort by urgency
    overdue_payments.sort(key=lambda x: x.days_overdue, reverse=True)
    due_today_payments.sort(key=lambda x: x.amount_due, reverse=True)
    upcoming_payments.sort(key=lambda x: x.days_until)
    
    # Limit for dashboard display
    overdue_payments = overdue_payments[:5]
    due_today_payments = due_today_payments[:5]
    upcoming_payments = upcoming_payments[:5]
    
    # Calculate summary statistics (after limiting for display)
    payment_summary = {
        'overdue_count': len(overdue_payments),
        'due_today_count': len(due_today_payments),
        'upcoming_count': len(upcoming_payments),
        'total_receivable': sum(inv.amount_due for inv in overdue_payments + due_today_payments + upcoming_payments)
    }

    return render(request, 'ecommerce/vendor_dashboard.html', {
        'user': request.user,
        'products': products,
        'categories': categories,
        'pending_acceptances_count': pending_acceptances_count,
        'awaiting_verification_count': awaiting_verification_count,
        'vendor_sold_units': vendor_sold_units,
        'vendor_earnings': vendor_earnings,
        'customer_insights': customer_insights,
        'total_commission_earned': total_commission_earned,
        'pending_commission_amount': pending_commission_amount,
        'approved_commission_amount': approved_commission_amount,
        'pending_commissions_count': pending_commissions.count(),
        'approved_commissions_count': approved_commissions.count(),
        'paid_commissions_count': paid_commissions.count(),
        'overdue_payments': overdue_payments,
        'due_today_payments': due_today_payments,
        'upcoming_payments': upcoming_payments,
        'payment_summary': payment_summary
    })

# Category CRUD
@login_required
def category_list(request):
    categories = Category.objects.all()
    
    # Calculate total products across all categories
    total_products = sum(category.products.count() for category in categories)
    
    return render(request, 'ecommerce/category_list.html', {
        'categories': categories,
        'total_products': total_products
    })

@login_required
def category_create(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        Category.objects.create(name=name)
        return redirect('category_list')
    return render(request, 'ecommerce/category_form.html')

@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    
    # Check if user is admin or vendor
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        category.name = name
        category.save()
        return redirect('category_list')
    
    return render(request, 'ecommerce/category_form.html', {'category': category, 'editing': True})

@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    
    # Check if user is admin or vendor
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        category_name = category.name
        category.delete()
        return redirect('category_list')
    
    return render(request, 'ecommerce/category_delete.html', {'category': category})

@login_required
def vendor_list(request):
    """List all vendor users (admin only)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    vendors = User.objects.filter(profile__role='VENDOR').select_related('profile')
    
    # Calculate total products across all vendors
    total_products = sum(vendor.products.count() for vendor in vendors)
    
    return render(request, 'ecommerce/vendor_list.html', {
        'vendors': vendors,
        'total_products': total_products
    })

@login_required
def vendor_edit(request, pk):
    """Edit vendor user (admin only)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    vendor = get_object_or_404(User, pk=pk, profile__role='VENDOR')
    
    if request.method == 'POST':
        # Update user info
        vendor.username = request.POST.get('username')
        vendor.email = request.POST.get('email')
        vendor.first_name = request.POST.get('first_name', '')
        vendor.last_name = request.POST.get('last_name', '')
        
        # Update profile
        vendor.profile.phone = request.POST.get('phone', '')
        vendor.profile.address = request.POST.get('address', '')
        vendor.profile.is_active = request.POST.get('is_active') == 'on'
        
        vendor.save()
        vendor.profile.save()
        
        return redirect('vendor_list')
    
    return render(request, 'ecommerce/vendor_edit.html', {'vendor': vendor})

@login_required
def vendor_delete(request, pk):
    """Delete vendor user (admin only)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    vendor = get_object_or_404(User, pk=pk, profile__role='VENDOR')
    
    if request.method == 'POST':
        vendor.delete()
        return redirect('vendor_list')
    
    return render(request, 'ecommerce/vendor_delete.html', {'vendor': vendor})

@login_required
def vendor_create(request):
    """Create new vendor user (admin only)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        
        # Validate passwords match
        if password != confirm_password:
            return render(request, 'ecommerce/vendor_create.html', {
                'error': 'Passwords do not match'
            })
        
        # Check if username already exists
        if User.objects.filter(username=username).exists():
            return render(request, 'ecommerce/vendor_create.html', {
                'error': 'Username already exists'
            })
        
        # Create user
        vendor = User.objects.create_user(
            username=username,
            password=password
        )
        
        # Create profile
        profile, created = Profile.objects.get_or_create(
            user=vendor,
            defaults={'role': 'VENDOR'}
        )
        
        # If profile already existed, update its role
        if not created:
            profile.role = 'VENDOR'
            profile.save()
        
        return redirect('vendor_list')
    
    return render(request, 'ecommerce/vendor_create.html')

@login_required
def vendor_reset_password(request, pk):
    """Reset vendor password (admin only)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    vendor = get_object_or_404(User, pk=pk, profile__role='VENDOR')
    
    if request.method == 'POST':
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        
        # Validate passwords match
        if password != confirm_password:
            return render(request, 'ecommerce/vendor_reset_password.html', {
                'vendor': vendor,
                'error': 'Passwords do not match'
            })
        
        # Set new password
        vendor.set_password(password)
        vendor.save()
        
        return redirect('vendor_list')
    
    return render(request, 'ecommerce/vendor_reset_password.html', {'vendor': vendor})

# Unified Product CRUD (handles both products and accessories)
@login_required
def unified_product_create(request):
    if request.method == 'POST':
        from decimal import Decimal, ROUND_HALF_UP
        
        # Get common fields
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        price = request.POST.get('price')
        cost_price = request.POST.get('cost_price') or None
        original_price = request.POST.get('original_price') or None
        brand_name = request.POST.get('brand_name', '')
        stock_quantity = request.POST.get('stock_quantity', 0)
        image_url = request.POST.get('image_url', '')
        thumbnail_image = request.FILES.get('thumbnail_image')
        gallery_images = request.FILES.getlist('gallery_images')
        product_type = request.POST.get('product_type', 'EYEWEAR')
        is_active = request.POST.get('is_active') == 'true'  # Handle checkbox
        
        # Convert prices to Decimal
        def normalize_price(value, allow_empty=False):
            if value is None or str(value).strip() == '':
                return None if allow_empty else Decimal('0.00')
            raw = str(value).strip().replace(',', '.')
            dec = Decimal(raw)
            if '.' in raw:
                return dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return dec.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        
        price = normalize_price(price, allow_empty=False)
        cost_price = normalize_price(cost_price, allow_empty=True)
        original_price = normalize_price(original_price, allow_empty=True)
        stock_quantity = int(stock_quantity) if stock_quantity else 0
        
        if product_type == 'EYEWEAR':
            # Handle eyewear product creation
            category_id = request.POST.get('category')
            gender = request.POST.get('gender', 'UNISEX')
            
            category = get_object_or_404(Category, id=category_id)
            product = Product.objects.create(
                name=name,
                description=description,
                price=price,
                cost_price=cost_price,
                original_price=original_price,
                brand_name=brand_name,
                category=category,
                vendor=request.user,
                image_url=image_url,
                thumbnail_image=thumbnail_image,
                gender=gender,
                stock_quantity=stock_quantity,
                is_active=is_active,
                product_type='EYEWEAR'
            )

            for img in gallery_images:
                ProductImage.objects.create(product=product, image=img)
            
            messages.success(request, f'Product "{product.name}" has been added successfully!')
            
        elif product_type == 'ACCESSORY':
            # Handle accessory creation
            accessory_type = request.POST.get('accessory_type')
            compatibility = request.POST.get('compatibility', 'UNIVERSAL')
            compatible_brands = request.POST.get('compatible_brands', '')
            
            accessory = Accessory.objects.create(
                name=name,
                description=description,
                price=price,
                cost_price=cost_price,
                original_price=original_price,
                accessory_type=accessory_type,
                compatibility=compatibility,
                compatible_brands=compatible_brands,
                stock_quantity=stock_quantity,
                vendor=request.user,
                image_url=image_url,
                thumbnail_image=thumbnail_image,
                is_active=is_active
            )
            
            # Handle gallery images
            for img in gallery_images:
                AccessoryImage.objects.create(accessory=accessory, image=img)
            
            messages.success(request, f'Accessory "{accessory.name}" has been added successfully!')
        
        # Redirect based on user role
        if request.user.profile.role == 'ADMIN':
            return redirect('admin_dashboard')
        else:
            return redirect('vendor_dashboard')
    
    categories = Category.objects.all()
    return render(request, 'ecommerce/product_form.html', {'categories': categories, 'editing': False})


@login_required
def accessory_create(request):
    if request.method == 'POST':
        from decimal import Decimal, ROUND_HALF_UP
        
        name = request.POST.get('name')
        description = request.POST.get('description')
        price = request.POST.get('price')
        original_price = request.POST.get('original_price')
        stock_quantity = request.POST.get('stock_quantity', 0)
        accessory_type = request.POST.get('accessory_type')
        compatibility = request.POST.get('compatibility')
        compatible_brands = request.POST.get('compatible_brands')
        thumbnail_image = request.FILES.get('thumbnail_image')
        gallery_images = request.FILES.getlist('gallery_images')
        
        # Convert prices to Decimal reliably
        def normalize_price(value):
            if value is None or str(value).strip() == '':
                return Decimal('0.00')
            raw = str(value).strip().replace(',', '.')
            dec = Decimal(raw)
            if '.' in raw:
                return dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return dec.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        
        price = normalize_price(price)
        original_price = normalize_price(original_price) if original_price else None
        stock_quantity = int(stock_quantity) if stock_quantity else 0
        
        # Create accessory
        accessory = Accessory.objects.create(
            name=name,
            description=description,
            price=price,
            original_price=original_price,
            accessory_type=accessory_type,
            compatibility=compatibility,
            compatible_brands=compatible_brands,
            vendor=request.user,
            stock_quantity=stock_quantity,
            thumbnail_image=thumbnail_image
        )
        
        for img in gallery_images:
            AccessoryImage.objects.create(accessory=accessory, image=img)
        
        messages.success(request, f'Accessory "{accessory.name}" has been added successfully!')
        
        if request.user.profile.role == 'ADMIN':
            return redirect('admin_dashboard')
        else:
            return redirect('vendor_dashboard')
    
    return render(request, 'ecommerce/accessory_form.html', {'editing': False})


@login_required
def accessory_edit(request, pk):
    accessory = get_object_or_404(Accessory, pk=pk)
    
    # Check if user is admin or the accessory vendor
    if request.user.profile.role != 'ADMIN' and accessory.vendor != request.user:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        price = request.POST.get('price')
        cost_price = request.POST.get('cost_price') or None
        original_price = request.POST.get('original_price') or None
        accessory_type = request.POST.get('accessory_type')
        compatibility = request.POST.get('compatibility')
        compatible_brands = request.POST.get('compatible_brands', '')
        stock_quantity = request.POST.get('stock_quantity', 0)
        image_url = request.POST.get('image_url', '')
        thumbnail_image = request.FILES.get('thumbnail_image')
        gallery_images = request.FILES.getlist('gallery_images')
        is_active = request.POST.get('is_active') == 'true'  # Handle checkbox
        
        # Convert prices to Decimal
        from decimal import ROUND_HALF_UP
        def normalize_price(value, allow_empty=False):
            if value is None or str(value).strip() == '':
                return None if allow_empty else Decimal('0.00')
            raw = str(value).strip().replace(',', '.')
            dec = Decimal(raw)
            if '.' in raw:
                return dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return dec.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        
        price = normalize_price(price, allow_empty=False)
        cost_price = normalize_price(cost_price, allow_empty=True)
        original_price = normalize_price(original_price, allow_empty=True)
        stock_quantity = int(stock_quantity) if stock_quantity else 0
        
        # Update accessory
        accessory.name = name
        accessory.description = description
        accessory.price = price
        accessory.cost_price = cost_price
        accessory.original_price = original_price
        accessory.accessory_type = accessory_type
        accessory.compatibility = compatibility
        accessory.compatible_brands = compatible_brands
        accessory.stock_quantity = stock_quantity
        accessory.image_url = image_url
        accessory.is_active = is_active
        
        if thumbnail_image:
            accessory.thumbnail_image = thumbnail_image
        
        accessory.save()
        
        # Handle gallery images
        # Only add new images if any were uploaded
        if gallery_images:
            for img in gallery_images:
                AccessoryImage.objects.create(accessory=accessory, image=img)
        
        messages.success(request, f'Accessory "{accessory.name}" updated successfully!')
        return redirect('product_list')
    
    categories = Category.objects.all()
    return render(request, 'ecommerce/accessory_form.html', {
        'categories': categories,
        'accessory': accessory,
        'editing': True
    })

@login_required
def accessory_delete(request, pk):
    accessory = get_object_or_404(Accessory, pk=pk)
    
    # Check if user is admin or the accessory vendor
    if request.user.profile.role != 'ADMIN' and accessory.vendor != request.user:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        accessory_name = accessory.name
        accessory.delete()
        messages.success(request, f'Accessory "{accessory_name}" has been deleted successfully!')
        return redirect('product_list')
    
    return render(request, 'ecommerce/accessory_delete.html', {'accessory': accessory})

@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    
    # Check if user is admin or vendor (vendors can edit any product)
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        from decimal import Decimal, ROUND_HALF_UP
        
        name = request.POST.get('name')
        description = request.POST.get('description')
        price = request.POST.get('price')
        cost_price = request.POST.get('cost_price') or None
        original_price = request.POST.get('original_price') or None
        brand_name = request.POST.get('brand_name', '')
        category_id = request.POST.get('category')
        gender = request.POST.get('gender')
        stock_quantity = request.POST.get('stock_quantity', 0)
        image_url = request.POST.get('image_url')
        thumbnail_image = request.FILES.get('thumbnail_image')
        gallery_images = request.FILES.getlist('gallery_images')
        is_active = request.POST.get('is_active') == 'true'  # Handle checkbox
        
        category = get_object_or_404(Category, id=category_id)
        
        # Convert prices to Decimal reliably (avoid float/locale quirks)
        def normalize_price(value, allow_empty=False):
            if value is None or str(value).strip() == '':
                return None if allow_empty else Decimal('0.00')
            raw = str(value).strip().replace(',', '.')
            dec = Decimal(raw)
            if '.' in raw:
                return dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return dec.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        
        price = normalize_price(price, allow_empty=False)
        cost_price = normalize_price(cost_price, allow_empty=True)
        original_price = normalize_price(original_price, allow_empty=True)
        
        # Convert stock_quantity to integer properly
        stock_quantity = int(stock_quantity) if stock_quantity else 0
        
        # Update product
        product.name = name
        product.description = description
        product.price = price
        product.cost_price = cost_price
        product.original_price = original_price
        product.brand_name = brand_name
        product.category = category
        product.gender = gender
        product.stock_quantity = stock_quantity
        product.image_url = image_url if image_url else ''  # Ensure never NULL
        product.is_active = is_active
        product.product_type = 'EYEWEAR'  # Ensure product_type is set
        
        if thumbnail_image:
            product.thumbnail_image = thumbnail_image
        
        product.save()
        
        # Add new gallery images
        for img in gallery_images:
            ProductImage.objects.create(product=product, image=img)
        
        messages.success(request, 'Product updated successfully!')
        return redirect('dashboard_redirect')
    
    categories = Category.objects.all()
    return render(request, 'ecommerce/product_form.html', {
        'categories': categories,
        'product': product,
        'editing': True
    })

@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    
    # Check if user is admin or vendor (vendors can delete any product)
    if request.user.profile.role not in ['ADMIN', 'VENDOR']:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Product deleted successfully!')
        return redirect('dashboard_redirect')
    
    return render(request, 'ecommerce/product_delete.html', {
        'user': request.user,
        'product': product
    })

def product_list(request):
    # Remove login requirement - allow public access
    category_filter = request.GET.get('category', '')
    collection_filter = request.GET.get('collection', '')
    
    products = Product.objects.all().order_by('-created_at')
    accessories = Accessory.objects.filter(is_active=True).order_by('-created_at')
    
    # Filter by category if specified
    if category_filter:
        if category_filter.lower() == 'men':
            products = products.filter(gender='MEN')
        elif category_filter.lower() == 'women':
            products = products.filter(gender='WOMEN')
        else:
            products = products.filter(category__name__icontains=category_filter)
            # Also filter accessories by type if it matches
            accessories = accessories.filter(accessory_type__icontains=category_filter)
    
    # Filter by collection if specified
    if collection_filter:
        # For now, we'll just return all products for collections
        # In a real implementation, you'd have a collection field in the Product model
        pass
    
    categories = Category.objects.all()
    total_value = sum(product.price * product.stock_quantity for product in products)
    total_value += sum(accessory.price * accessory.stock_quantity for accessory in accessories)
    
    return render(request, 'ecommerce/product_list.html', {
        'user': request.user,
        'products': products,
        'accessories': accessories,
        'categories': categories,
        'total_value': total_value
    })

@login_required
def country_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    countries = Country.objects.all().order_by('name')
    return render(request, 'admin/country_management.html', {'countries': countries})

@login_required
def country_create(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code').upper()
        is_active = request.POST.get('is_active') == 'on'
        
        Country.objects.create(name=name, code=code, is_active=is_active)
        messages.success(request, 'Country created successfully!')
        return redirect('country_management')
    
    return render(request, 'admin/country_form.html', {})

@login_required
def country_edit(request, pk):
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    country = get_object_or_404(Country, pk=pk)
    
    if request.method == 'POST':
        country.name = request.POST.get('name')
        country.code = request.POST.get('code').upper()
        country.is_active = request.POST.get('is_active') == 'on'
        country.save()
        
        messages.success(request, 'Country updated successfully!')
        return redirect('country_management')
    
    return render(request, 'admin/country_form.html', {'country': country})

@login_required
def country_delete(request, pk):
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    country = get_object_or_404(Country, pk=pk)
    
    if request.method == 'POST':
        country.delete()
        messages.success(request, 'Country deleted successfully!')
        return redirect('country_management')
    
    return render(request, 'admin/country_delete.html', {'country': country})

def product_detail(request, pk):
    # Try to find as product first, then as accessory
    try:
        product = Product.objects.get(pk=pk)
        is_product = True
        item = product
    except Product.DoesNotExist:
        try:
            accessory = Accessory.objects.get(pk=pk, is_active=True)
            is_product = False
            item = accessory
        except Accessory.DoesNotExist:
            raise Http404("No product or accessory found matching the query")
    
    # Track view
    ip_address = request.META.get('REMOTE_ADDR')
    if request.user.is_authenticated:
        if is_product:
            ProductView.objects.get_or_create(
                user=request.user,
                product=product,
                ip_address=ip_address,
                defaults={'created_at': timezone.now()}
            )
        else:
            # For accessories, we could create an AccessoryView model if needed
            pass
    else:
        if is_product:
            ProductView.objects.get_or_create(
                user=None,
                product=product,
                ip_address=ip_address,
                defaults={'created_at': timezone.now()}
            )
        else:
            pass
    
    # Update view count
    if is_product:
        Product.objects.filter(pk=pk).update(views=F('views') + 1)
    
    # Check if user likes this item
    user_liked = False
    if request.user.is_authenticated:
        if is_product:
            user_liked = ProductLike.objects.filter(user=request.user, product=product).exists()
        else:
            # For accessories, we could implement accessory likes if needed
            pass
    else:
        if is_product:
            # Check if guest liked this product
            if request.session.session_key:
                user_liked = ProductLike.objects.filter(
                    user__isnull=True,
                    product=product,
                    session_id=request.session.session_key
                ).exists()
        else:
            pass
    
    template_name = 'ecommerce/product_detail.html' if is_product else 'ecommerce/accessory_detail.html'
    
    return render(request, template_name, {
        'user': request.user,
        'product': item if is_product else None,
        'accessory': item if not is_product else None,
        'user_liked': user_liked
    })

# Cart views
def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        # Get or create session ID
        if not request.session.session_key:
            request.session.create()
        session_id = request.session.session_key
        try:
            cart, created = Cart.objects.get_or_create(session_id=session_id, user__isnull=True)
        except Cart.MultipleObjectsReturned:
            # If multiple carts exist for the same session, use the first one
            cart = Cart.objects.filter(session_id=session_id, user__isnull=True).first()
    return cart

def view_cart(request):
    cart = get_or_create_cart(request)
    cart_items = cart.items.all()
    return render(request, 'ecommerce/cart.html', {
        'cart': cart,
        'cart_items': cart_items
    })

@require_POST
def add_to_cart(request, product_id):
    # Try to get as Product first, then as Accessory
    product_obj = None
    accessory_obj = None
    item_name = None

    try:
        product_obj = Product.objects.get(id=product_id)
        item_name = product_obj.name
    except Product.DoesNotExist:
        try:
            accessory_obj = Accessory.objects.get(id=product_id, is_active=True)
            item_name = accessory_obj.name
        except Accessory.DoesNotExist:
            raise Http404("No product or accessory found matching the query")

    cart = get_or_create_cart(request)
    quantity = int(request.POST.get('quantity', 1))

    if product_obj:
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product_obj,
            accessory=None,
            defaults={'quantity': quantity}
        )
    else:
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=None,
            accessory=accessory_obj,
            defaults={'quantity': quantity}
        )

    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    messages.success(request, f'{item_name} added to cart!')
    return redirect('view_cart')

@require_POST
def update_cart(request, item_id):
    cart = get_or_create_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    quantity = int(request.POST.get('quantity', 1))
    
    if quantity > 0:
        cart_item.quantity = quantity
        cart_item.save()
    else:
        cart_item.delete()
    
    return redirect('view_cart')

@require_POST
def remove_from_cart(request, item_id):
    cart = get_or_create_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    cart_item.delete()
    messages.success(request, 'Item removed from cart!')
    return redirect('view_cart')

# Product like views
@require_POST
def like_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    
    # Get or create session ID for guest users
    if not request.user.is_authenticated:
        if not request.session.session_key:
            request.session.create()
        session_id = request.session.session_key
        
        # Check if guest already liked this product
        existing_like = ProductLike.objects.filter(
            user__isnull=True,
            product=product,
            session_id=session_id
        ).first()
        
        if existing_like:
            existing_like.delete()
            Product.objects.filter(id=product_id).update(likes=F('likes') - 1)
            return JsonResponse({'liked': False, 'likes_count': product.get_total_likes() - 1})
        else:
            # Create guest like with session ID
            ProductLike.objects.create(
                user=None,
                product=product,
                session_id=session_id
            )
            Product.objects.filter(id=product_id).update(likes=F('likes') + 1)
            return JsonResponse({'liked': True, 'likes_count': product.get_total_likes() + 1})
    else:
        # Original logic for authenticated users
        like, created = ProductLike.objects.get_or_create(
            user=request.user,
            product=product
        )
        
        if created:
            Product.objects.filter(id=product_id).update(likes=F('likes') + 1)
            return JsonResponse({'liked': True, 'likes_count': product.get_total_likes() + 1})
        else:
            like.delete()
            Product.objects.filter(id=product_id).update(likes=F('likes') - 1)
            return JsonResponse({'liked': False, 'likes_count': product.get_total_likes() - 1})

# Checkout and Order views
def process_checkout(request):
    if request.method == 'POST':
        # Get form data
        fullname = request.POST.get('fullname')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        country_id = request.POST.get('country')
        region = request.POST.get('region')
        address = request.POST.get('address')
        payment_method = request.POST.get('payment_method')
        currency = request.POST.get('currency')
        
        # Validate required fields
        if not all([fullname, phone, email, country_id, address, payment_method]):
            messages.error(request, 'Please fill in all required fields.')
            return redirect('checkout')
        
        try:
            # Get or create cart
            cart = get_or_create_cart(request)
            cart_items = cart.items.all()
            
            if not cart_items:
                messages.error(request, 'Your cart is empty.')
                return redirect('view_cart')
            
            # Calculate total
            total_price = sum(item.get_total_price() for item in cart_items)
            
            # NOTE: No minimum price validation - allow any total amount
            # This ensures products priced under $10.00 can be processed
            
            # Check stock availability for both products and accessories
            out_of_stock_items = []
            for item in cart_items:
                if item.product and item.product.stock_quantity < item.quantity:
                    out_of_stock_items.append(f"{item.product.name} (available: {item.product.stock_quantity}, requested: {item.quantity})")
                elif item.accessory and item.accessory.stock_quantity < item.quantity:
                    out_of_stock_items.append(f"{item.accessory.name} (available: {item.accessory.stock_quantity}, requested: {item.quantity})")
            
            if out_of_stock_items:
                messages.error(request, f'Some items are out of stock: {", ".join(out_of_stock_items)}. Please update your cart.')
                return redirect('view_cart')
            
            # Get exchange rate
            exchange_rate = ExchangeRate.objects.first()
            if not exchange_rate:
                messages.error(request, 'Exchange rate not configured')
                return redirect('checkout')
            
            # Create order
            order_number = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                guest_fullname=fullname,
                guest_phone=phone,
                guest_email=email,
                guest_country_id=country_id,
                guest_region=region,
                guest_address=address,
                contact_email=request.user.email if request.user.is_authenticated else email,
                contact_phone=getattr(request.user.profile, 'phone', '') if request.user.is_authenticated else phone,
                shipping_address=address,
                order_number=order_number,
                total_amount=total_price,
                currency='USD',
                payment_method=payment_method,
                status='PENDING_VERIFICATION'
            )
            
            # Create order items for both products and accessories
            for item in cart_items:
                if item.product:
                    # Create order item for product
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        price=item.product.price
                    )
                    
                    # Create commission for vendor (10% of product price)
                    commission_rate = Decimal('0.10')  # 10% commission
                    commission_amount = item.get_total_price() * commission_rate
                    
                    commission = VendorCommission.objects.create(
                        vendor=item.product.vendor,
                        order=order,
                        product=item.product,
                        commission_type='SALE',
                        amount=commission_amount,
                        commission_rate=commission_rate * 100,  # Store as percentage
                        sale_amount=item.get_total_price(),
                        notes=f"Commission for selling {item.quantity}x {item.product.name} in order {order_number}"
                    )
                
                elif item.accessory:
                    # Create order item for accessory
                    OrderItem.objects.create(
                        order=order,
                        accessory=item.accessory,
                        quantity=item.quantity,
                        price=item.accessory.price
                    )
                    
                    # Create commission for vendor (10% of accessory price)
                    commission_rate = Decimal('0.10')  # 10% commission
                    commission_amount = item.get_total_price() * commission_rate
                    
                    commission = VendorCommission.objects.create(
                        vendor=item.accessory.vendor,
                        order=order,
                        accessory=item.accessory,
                        commission_type='SALE',
                        amount=commission_amount,
                        commission_rate=commission_rate * 100,  # Store as percentage
                        sale_amount=item.get_total_price(),
                        notes=f"Commission for selling {item.quantity}x {item.accessory.name} in order {order_number}"
                    )
            
            # Clear cart after successful order
            cart.items.all().delete()
            
            messages.success(request, f'Order {order_number} created successfully!')
            return redirect('order_confirmation', order_id=order.id)
            
        except Exception as e:
            messages.error(request, f'Error processing checkout: {str(e)}')
            return redirect('checkout')
    
    return redirect('checkout')

def checkout(request):
    cart = get_or_create_cart(request)
    cart_items = cart.items.all()
    
    if not cart_items:
        messages.warning(request, 'Your cart is empty!')
        return redirect('view_cart')
    
    countries = Country.objects.filter(is_active=True)
    admin_contacts = AdminContact.objects.filter(is_active=True)
    total_price = cart.get_total_price()
    print(f"DEBUG - Cart total: {total_price}")  # Debug line
    print(f"DEBUG - Cart items: {cart.items.count()}")  # Debug line
    
    # Add discount info to each cart item
    for item in cart_items.all():
        original_price = item.product.original_price or item.product.price
        current_price = item.product.price
        discount_percentage = 0
        discount_amount = 0
        if original_price and original_price > current_price:
            discount_amount = original_price - current_price
            discount_percentage = ((original_price - current_price) / original_price) * 100
        
        # Add discount info as attributes to the item object
        item.original_price_display = f"{original_price:.2f}"
        item.current_price_display = f"{current_price:.2f}"
        item.discount_amount_display = f"{discount_amount:.2f}"
        item.discount_percentage_display = f"{discount_percentage:.1f}"
        
        print(f"DEBUG - Item: {item.product.name}, ID: {item.id}, Original: {original_price}, Current: {current_price}, Current Type: {type(current_price)}, Discount: {discount_percentage:.1f}%, Qty: {item.quantity}, Total: {item.get_total_price()}")
        
        print(f"DEBUG - Display values - Original: '{item.original_price_display}', Current: '{item.current_price_display}', Discount: '{item.discount_amount_display}'")
        
        print(f"DEBUG - Item: {item.product.name}, ID: {item.id}, Original: {original_price}, Current: {current_price}, Discount: {discount_percentage:.1f}%, Qty: {item.quantity}, Total: {item.get_total_price()}")
    
    return render(request, 'ecommerce/checkout.html', {
        'cart_items': cart_items,
        'cart': cart,
        'total_price': total_price,
        'countries': countries,
        'admin_contacts': admin_contacts
    })
    
    if request.method == 'POST':
        fullname = request.POST.get('fullname')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        country_id = request.POST.get('country')
        region = request.POST.get('region')
        address = request.POST.get('address')
        payment_method_id = request.POST.get('payment_method')
        currency = request.POST.get('currency', 'USD')
        
        country = get_object_or_404(Country, id=country_id)
        payment_method = get_object_or_404(PaymentMethod, id=payment_method_id)
        
        # Generate order number
        order_number = f"ORD-{timezone.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
        
        # Create order
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            guest_fullname=fullname if not request.user.is_authenticated else None,
            guest_phone=phone if not request.user.is_authenticated else None,
            guest_email=email if not request.user.is_authenticated else None,
            guest_country=country if not request.user.is_authenticated else None,
            guest_region=region if not request.user.is_authenticated else None,
            guest_address=address if not request.user.is_authenticated else None,
            contact_email=email,
            contact_phone=phone,
            shipping_address=address,
            order_number=order_number,
            total_amount=total_price,
            currency=currency,
            payment_method=payment_method,
            status='PENDING_VERIFICATION'  # Set to pending verification instead of pending
        )
        
        # Handle currency conversion
        if currency == 'SLSH':
            exchange_rate = ExchangeRate.objects.filter(
                from_currency='USD',
                to_currency='SLSH'
            ).first()
            
            if exchange_rate:
                order.exchange_rate = exchange_rate.rate
                order.converted_amount = total_price * exchange_rate.rate
                order.save()
        
        # Create order items
        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price
            )
        
        # Clear cart
        cart.items.all().delete()
        
        messages.success(request, f'Order {order_number} created successfully!')
        return redirect('order_confirmation', order_id=order.id)
    
    return render(request, 'ecommerce/checkout.html', {
        'cart_items': cart_items,
        'cart': cart,
        'total_price': total_price,
        'countries': countries,
        'admin_contacts': admin_contacts
    })

def order_confirmation(request, order_id):
    try:
        # Check if user is admin or vendor - they can see any order
        if request.user.is_authenticated and hasattr(request.user, 'profile') and request.user.profile.role in ['ADMIN', 'VENDOR']:
            order = Order.objects.get(id=order_id)
        elif request.user.is_authenticated:
            # Regular users can only see their own orders
            order = Order.objects.get(id=order_id, user=request.user)
        else:
            # Guest users can only see guest orders
            order = Order.objects.get(id=order_id, user__isnull=True)
    except Order.DoesNotExist:
        messages.error(request, f'Order #{order_id} not found or you do not have permission to view it.')
        return redirect('home')  # or redirect to order history if user is authenticated
    
    admin_contacts = AdminContact.objects.filter(is_active=True)
    
    return render(request, 'ecommerce/order_confirmation.html', {
        'order': order,
        'admin_contacts': admin_contacts
    })

def order_history(request):
    if request.user.is_authenticated:
        orders = Order.objects.filter(user=request.user).order_by('-created_at')
    else:
        # For guests, we could implement email-based order lookup
        orders = Order.objects.none()
    
    # Also include guest orders if user is admin (for testing)
    if request.user.is_authenticated and hasattr(request.user, 'profile') and request.user.profile.role == 'ADMIN':
        guest_orders = Order.objects.filter(user__isnull=True).order_by('-created_at')
        orders = (orders | guest_orders).distinct().order_by('-created_at')
    
    return render(request, 'ecommerce/order_history.html', {'orders': orders})

def order_detail(request, order_id):
    if request.user.is_authenticated and hasattr(request.user, 'profile') and request.user.profile.role == 'ADMIN':
        # Admin can see any order
        order = get_object_or_404(Order, id=order_id)
    elif request.user.is_authenticated and hasattr(request.user, 'profile') and request.user.profile.role == 'VENDOR':
        # Vendors can see any order (like in verification views)
        order = get_object_or_404(Order, id=order_id)
    elif request.user.is_authenticated:
        # Regular users can only see their own orders
        order = get_object_or_404(Order, id=order_id, user=request.user)
    else:
        # Guests can only see guest orders
        order = get_object_or_404(Order, id=order_id, user__isnull=True)
    
    return render(request, 'ecommerce/order_detail.html', {
        'user': request.user,
        'order': order
    })

def cart_to_payment(request):
    """Convert cart to order and go to payment form"""
    cart = get_or_create_cart(request)
    cart_items = cart.items.all()
    
    if not cart_items:
        messages.warning(request, 'Your cart is empty!')
        return redirect('view_cart')
    
    countries = Country.objects.filter(is_active=True)
    admin_contacts = AdminContact.objects.filter(is_active=True)
    total_price = cart.get_total_price()
    
    if request.method == 'POST':
        order_id = request.POST.get('order_id')
        
        # Always create a new order when form is submitted (order_id will be 0 for new checkouts)
        if order_id == "0" or order_id is None or not Order.objects.filter(id=order_id).exists():
            # Create a new order
            order_number = f"ORD-{timezone.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                order_number=order_number,
                total_amount=total_price,
                shipping_address="Auto-generated",
                contact_email="guest@example.com",
                status='PENDING_VERIFICATION'
            )
            
            # Add items to the order
            for item in cart_items:
                if item.product:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        price=item.product.price
                    )
                elif item.accessory:
                    OrderItem.objects.create(
                        order=order,
                        accessory=item.accessory,
                        quantity=item.quantity,
                        price=item.accessory.price
                    )
        else:
            # Use existing order
            order = Order.objects.get(id=order_id)

        fullname = request.POST.get('fullname')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        country_id = request.POST.get('country')
        region = request.POST.get('region')
        address = request.POST.get('address')
        payment_method_id = request.POST.get('payment_method')
        currency = request.POST.get('currency', 'USD')
        
        country = get_object_or_404(Country, id=country_id)

        # Update order with form data
        order.guest_fullname = fullname
        order.guest_phone = phone
        order.guest_email = email
        order.guest_country = country
        order.guest_region = region
        order.guest_address = address
        order.contact_email = email
        order.contact_phone = phone
        order.shipping_address = address
        order.currency = currency
        
        if payment_method_id:
            order.payment_method_id = payment_method_id
            
        # Handle currency conversion for SLSH
        if currency == 'SLSH':
            exchange_rate = ExchangeRate.objects.first()
            if exchange_rate:
                order.exchange_rate = exchange_rate.rate
                order.converted_amount = order.total_amount * exchange_rate.rate
        
        order.save()
        
        # Create verification record so it shows up in Admin Dashboard
        OrderVerification.objects.get_or_create(order=order)
        
        # Clear cart after successful order placement
        cart.items.all().delete()
        
        messages.success(request, f'Order {order.order_number} created successfully!')
        return redirect('order_confirmation', order_id=order.id)

    # GET request: Show checkout page without creating an order yet
    # Prepare order items data for display without creating actual order records
    order_items_with_totals = []
    for item in cart_items:
        # Create a temporary object-like structure for display purposes
        if item.product:
            temp_item = type('TempItem', (), {
                'product': item.product,
                'accessory': None,
                'quantity': item.quantity,
                'price': item.product.price,
                'calculated_total': item.quantity * item.product.price
            })()
        elif item.accessory:
            temp_item = type('TempItem', (), {
                'product': None,
                'accessory': item.accessory,
                'quantity': item.quantity,
                'price': item.accessory.price,
                'calculated_total': item.quantity * item.accessory.price
            })()
        else:
            continue  # Skip if neither product nor accessory exists
        order_items_with_totals.append(temp_item)
    
    # Get exchange rate
    exchange_rate = ExchangeRate.objects.first()
    if not exchange_rate:
        messages.error(request, 'Exchange rate not configured')
        return redirect('view_cart')
    
    return render(request, 'ecommerce/checkout.html', {
        'order': None,  # No order created yet
        'exchange_rate': exchange_rate,
        'countries': countries,
        'admin_contacts': admin_contacts,
        'total_price': total_price,
        'order_items_with_totals': order_items_with_totals
    })

@login_required
def payment_form(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    
    # Allow access to own orders, admin, or vendor (for market research)
    if not request.user.is_authenticated:
        return redirect('login_view')
    
    user_role = getattr(request.user.profile, 'role', None) if hasattr(request.user, 'profile') else None
    
    # Admin can see any order
    if user_role == 'ADMIN':
        pass  # Allow access
    # Vendor can see any order (for market research)
    elif user_role == 'VENDOR':
        pass  # Allow access
    # Regular users can only see their own orders
    elif order.user != request.user and not (order.user is None and order.guest_email == request.user.email):
        return redirect('index')
    
    # Get exchange rate
    exchange_rate = ExchangeRate.objects.first()
    if not exchange_rate:
        messages.error(request, 'Exchange rate not configured')
        return redirect('checkout')
    
    return render(request, 'ecommerce/payment_form.html', {
        'order': order,
        'exchange_rate': exchange_rate
    })

# API endpoints
def api_payment_methods(request):
    """Return all active payment methods with their countries and currency-specific commands"""
    payment_methods = PaymentMethod.objects.filter(is_active=True).prefetch_related('countries')
    
    data = []
    for pm in payment_methods:
        # Prefer explicit templates; forms already auto-build them from USSD + merchant
        usd_template = pm.usd_command_template or ''
        slsh_template = pm.slsh_command_template or ''

        data.append({
            'id': pm.id,
            'name': pm.get_name_display(),
            'countries': [country.id for country in pm.countries.all()],
            # Use the templates configured (or auto-built) in the admin.
            'usd_command_template': usd_template,
            'slsh_command_template': slsh_template,
            'phone_command_template': pm.phone_command_template or '',
        })
    
    return JsonResponse(data, safe=False)

def api_exchange_rate(request):
    """Return current USD to SLSH exchange rate"""
    exchange_rate = ExchangeRate.objects.filter(
        from_currency='USD',
        to_currency='SLSH'
    ).first()
    
    if exchange_rate:
        return JsonResponse({
            'rate': float(exchange_rate.rate),
            'updated_at': exchange_rate.updated_at.isoformat()
        })
    else:
        return JsonResponse({'rate': None, 'error': 'No exchange rate found'})

# Admin management views
@login_required
def exchange_rate_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST)
        if form.is_valid():
            # Set the updated_by field before saving
            exchange_rate = form.save(commit=False)
            exchange_rate.updated_by = request.user
            exchange_rate.save()
            messages.success(request, 'Exchange rate updated successfully!')
            return redirect('exchange_rate_management')
    
    exchange_rates = ExchangeRate.objects.all().order_by('-updated_at')
    current_rate = ExchangeRate.objects.filter(
        from_currency='USD',
        to_currency='SLSH'
    ).first()
    
    return render(request, 'admin/exchange_rate_management.html', {
        'exchange_rates': exchange_rates,
        'current_rate': current_rate
    })

@login_required
def contact_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    if request.method == 'POST':
        form = AdminContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Contact updated successfully!')
            return redirect('contact_management')
    
    contacts = AdminContact.objects.all().order_by('-created_at')
    return render(request, 'admin/contact_management.html', {
        'user': request.user,
        'contacts': contacts
    })

@login_required
def verification_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    pending_verifications = OrderVerification.objects.filter(
        is_verified=False,
        order__status='PENDING_VERIFICATION'
    ).select_related('order').order_by('-created_at')
    
    # Handle search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        pending_verifications = pending_verifications.filter(
            Q(order__order_number__icontains=search_query) |
            Q(order__user__username__icontains=search_query) |
            Q(order__user__email__icontains=search_query) |
            Q(order__guest_fullname__icontains=search_query) |
            Q(order__guest_email__icontains=search_query) |
            Q(order__contact_phone__icontains=search_query) |
            Q(order__guest_phone__icontains=search_query)
        ).select_related('order').order_by('-created_at')
    
    selected_verification = None
    select_id = request.GET.get('select')
    if select_id:
        selected_verification = get_object_or_404(
            OrderVerification.objects.select_related('order__user'), 
            id=select_id
        )

    if request.method == 'POST':
        verification_id = request.POST.get('verification_id')
        if verification_id:
            verification = get_object_or_404(OrderVerification, id=verification_id)
    
    return render(request, 'admin/verification_management.html', {
        'user': request.user,
        'pending_verifications': pending_verifications,
        'verification': selected_verification,
        'search_query': search_query
    })

@login_required
def order_search(request):
    """Search for orders by order ID or customer information"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    search_query = request.GET.get('search', '')
    orders = []
    
    if search_query:
        orders = Order.objects.filter(
            Q(order_number__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(guest_fullname__icontains=search_query) |
            Q(guest_email__icontains=search_query) |
            Q(contact_phone__icontains=search_query) |
            Q(guest_phone__icontains=search_query)
        ).select_related('user').prefetch_related('items__product', 'items__accessory').order_by('-created_at')
    
    return render(request, 'admin/order_search.html', {
        'user': request.user,
        'orders': orders,
        'search_query': search_query
    })

@login_required
def admin_verification_history(request):
    """Show admin's verification history (verified and rejected orders)"""
    if request.user.profile.role != 'ADMIN':
        return redirect('dashboard_redirect')
    
    # Get orders verified by this admin
    verified_orders = OrderVerification.objects.filter(
        verified_by=request.user,
        is_verified=True
    ).select_related('order', 'order__user').prefetch_related('order__items__product', 'order__items__accessory').order_by('-verified_at')
    
    # Get orders rejected by this admin
    rejected_orders = OrderVerification.objects.filter(
        verified_by=request.user,
        is_verified=False,
        verified_at__isnull=False  # Only show actual rejections, not pending
    ).select_related('order', 'order__user').prefetch_related('order__items__product', 'order__items__accessory').order_by('-verified_at')
    
    return render(request, 'admin/verification_history.html', {
        'user': request.user,
        'verified_orders': verified_orders,
        'rejected_orders': rejected_orders
    })

@login_required
def product_acceptance_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    if request.method == 'POST':
        acceptance_id = request.POST.get('acceptance_id')
        if acceptance_id:
            acceptance = get_object_or_404(ProductAcceptance, id=acceptance_id)
            form = ProductAcceptanceForm(request.POST, instance=acceptance)
            if form.is_valid():
                form.save()
                messages.success(request, 'Acceptance updated successfully!')
                return redirect('product_acceptance_management')
    
    unaccepted_products = Product.objects.filter(acceptance__isnull=True)
    acceptances = ProductAcceptance.objects.select_related('product', 'vendor').all()
    
    return render(request, 'admin/product_acceptance_management.html', {
        'unaccepted_products': unaccepted_products,
        'acceptances': acceptances,
        'vendors': User.objects.filter(profile__role='VENDOR')
    })

@login_required
def payment_method_management(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    if request.method == 'POST':
        form = PaymentMethodForm(request.POST)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, 'Payment method added successfully!')
                return redirect('payment_method_management')
            except Exception as e:
                messages.error(request, f'Error saving payment method: {str(e)}')
                # Log the error for debugging
                print(f"Payment method save error: {e}")
        else:
            # Form validation errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field.replace("_", " ").title()}: {error}')
    
    payment_methods = PaymentMethod.objects.all().order_by('-created_at')
    countries = Country.objects.all()
    return render(request, 'admin/payment_method_management.html', {
        'payment_methods': payment_methods,
        'countries': countries,
        'form': PaymentMethodForm()  # Empty form for new payment method
    })

# Admin edit/delete views
@login_required
def edit_admin_contact(request, contact_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    contact = get_object_or_404(AdminContact, id=contact_id)
    if request.method == 'POST':
        form = AdminContactForm(request.POST, instance=contact)
        if form.is_valid():
            form.save()
            messages.success(request, 'Contact updated successfully!')
            return redirect('contact_management')
    
    return render(request, 'admin/contact_form.html', {
        'form': AdminContactForm(instance=contact)
    })

@login_required
def delete_admin_contact(request, contact_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    contact = get_object_or_404(AdminContact, id=contact_id)
    if request.method == 'POST':
        contact.delete()
        messages.success(request, 'Contact deleted successfully!')
        return redirect('contact_management')

@login_required
def edit_payment_method(request, method_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    payment_method = get_object_or_404(PaymentMethod, id=method_id)
    if request.method == 'POST':
        form = PaymentMethodForm(request.POST, instance=payment_method)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, 'Payment method updated successfully!')
                return redirect('payment_method_management')
            except Exception as e:
                messages.error(request, f'Error updating payment method: {str(e)}')
                # Log the error for debugging
                print(f"Payment method update error: {e}")
        else:
            # Form validation errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field.replace("_", " ").title()}: {error}')
    
    countries = Country.objects.all()
    return render(request, 'admin/payment_method_form.html', {
        'form': PaymentMethodForm(instance=payment_method),
        'countries': countries
    })

@login_required
def delete_payment_method(request, method_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    payment_method = get_object_or_404(PaymentMethod, id=method_id)
    if request.method == 'POST':
        payment_method.delete()
        messages.success(request, 'Payment method deleted successfully!')
        return redirect('payment_method_management')

@login_required
def edit_exchange_rate(request, rate_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    rate = get_object_or_404(ExchangeRate, id=rate_id)
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST, instance=rate)
        if form.is_valid():
            form.save()
            messages.success(request, 'Exchange rate updated successfully!')
            return redirect('exchange_rate_management')
    
    return render(request, 'admin/exchange_rate_form.html', {
        'form': ExchangeRateForm(instance=rate)
    })

@login_required
def delete_exchange_rate(request, rate_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    rate = get_object_or_404(ExchangeRate, id=rate_id)
    if request.method == 'POST':
        rate.delete()
        messages.success(request, 'Exchange rate deleted successfully!')
        return redirect('exchange_rate_management')

@login_required
def verify_order(request, verification_id):
    print(f"DEBUG: verify_order called with verification_id: {verification_id}")
    print(f"DEBUG: User: {request.user}, Role: {getattr(request.user.profile, 'role', 'NO_PROFILE')}")
    
    if request.user.profile.role != 'ADMIN':
        print(f"DEBUG: User is not admin, redirecting to vendor_dashboard")
        return redirect('vendor_dashboard')
    
    verification = get_object_or_404(OrderVerification, id=verification_id)
    print(f"DEBUG: Found verification: {verification.id}, Order: {verification.order.order_number}")
    
    if request.method == 'POST':
        print(f"DEBUG: POST request received, processing verification action")
        action = request.POST.get('action', 'verify')
        notes = request.POST.get('notes', '')

        was_verified = verification.is_verified
        verification.notes = notes

        if action == 'reject':
            verification.is_verified = False
            verification.verified_at = timezone.now()
            verification.verified_by = request.user
            verification.save()

            # Mark order as cancelled when rejected
            verification.order.status = 'CANCELLED'
            verification.order.save()

            messages.info(request, f'Order {verification.order.order_number} rejected.')
            return redirect('verification_management')

        # Default action: verify
        if not was_verified:
            verification.is_verified = True
            verification.verified_at = timezone.now()
            verification.verified_by = request.user
            verification.save()
            print(f"DEBUG: Verification saved with ID: {verification.id}")

            # Refresh from database to get the updated verification object
            verification.refresh_from_db()
            print(f"DEBUG: Refreshed verification - Is verified: {verification.is_verified}")

            # Update order status to VERIFIED
            verification.order.status = 'VERIFIED'
            verification.order.save()
            print(f"DEBUG: Order status updated to VERIFIED")

            # Deduct stock and increment sold count for each item (products and accessories)
            try:
                for item in verification.order.items.all():
                    if item.product:
                        # Handle product stock deduction
                        product = item.product
                        print(f"DEBUG: Processing product - {product.name}, Quantity: {item.quantity}, Current Stock: {product.stock_quantity}")
                        
                        if product.stock_quantity >= item.quantity:
                            product.stock_quantity -= item.quantity
                            print(f"DEBUG: Product stock deducted to: {product.stock_quantity}")
                        else:
                            print(f"DEBUG: Insufficient product stock! Setting to 0. Was: {product.stock_quantity}, Requested: {item.quantity}")
                            product.stock_quantity = 0
                        
                        product.total_sold += item.quantity
                        print(f"DEBUG: Product total sold incremented to: {product.total_sold}")
                        product.save()
                        print(f"DEBUG: Product saved successfully")
                    
                    elif item.accessory:
                        # Handle accessory stock deduction
                        accessory = item.accessory
                        print(f"DEBUG: Processing accessory - {accessory.name}, Quantity: {item.quantity}, Current Stock: {accessory.stock_quantity}")
                        
                        if accessory.stock_quantity >= item.quantity:
                            accessory.stock_quantity -= item.quantity
                            print(f"DEBUG: Accessory stock deducted to: {accessory.stock_quantity}")
                        else:
                            print(f"DEBUG: Insufficient accessory stock! Setting to 0. Was: {accessory.stock_quantity}, Requested: {item.quantity}")
                            accessory.stock_quantity = 0
                        
                        accessory.total_sold += item.quantity
                        print(f"DEBUG: Accessory total sold incremented to: {accessory.total_sold}")
                        accessory.save()
                        print(f"DEBUG: Accessory saved successfully")

                print(f"DEBUG: Stock deduction completed for all items")
                
                # Create acceptance records for vendors per order item (only for products)
                for item in verification.order.items.all():
                    if item.product:  # Only create acceptance for products, not accessories
                        try:
                            ProductAcceptance.objects.get(product=item.product)
                            print(f"ProductAcceptance already exists for product {item.product.name}")
                        except ProductAcceptance.DoesNotExist:
                            ProductAcceptance.objects.create(
                                product=item.product,
                                vendor=item.product.vendor,
                                is_accepted=False
                            )
                            print(f"Created ProductAcceptance for product {item.product.name}")
                        except Exception as e:
                            print(f"Error creating ProductAcceptance: {e}")
                
                messages.success(request, f'Order {verification.order.order_number} verified. Stock quantities updated. Vendors notified.')
            except Exception as e:
                print(f"ERROR: Stock deduction failed: {str(e)}")
                messages.error(request, f'Order verified but stock deduction failed: {str(e)}')
        else:
            # Check if stock was already deducted by comparing total_sold with order items
            stock_needs_update = False
            for item in verification.order.items.all():
                expected_sold = sum(oi.quantity for oi in OrderItem.objects.filter(product=item.product) 
                                 if oi.order.status in ['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED'])
                if item.product.total_sold < expected_sold:
                    stock_needs_update = True
                    break
            
            if stock_needs_update:
                print(f"DEBUG: Order already verified but stock needs updating")
                try:
                    for item in verification.order.items.all():
                        product = item.product
                        print(f"DEBUG: Updating stock for - Product: {product.name}, Quantity: {item.quantity}, Current Stock: {product.stock_quantity}")
                        
                        if product.stock_quantity >= item.quantity:
                            product.stock_quantity -= item.quantity
                        else:
                            product.stock_quantity = 0
                        
                        product.total_sold += item.quantity
                        product.save()
                        print(f"DEBUG: Stock updated for already verified order")
                    
                    messages.success(request, f'Order {verification.order.order_number} stock quantities updated.')
                except Exception as e:
                    print(f"ERROR: Stock update failed: {str(e)}")
                    messages.error(request, f'Stock update failed: {str(e)}')
            else:
                messages.info(request, f'Order {verification.order.order_number} is already verified and stock is up to date.')

        return redirect('verification_management')
    
    return redirect('verification_management')

@login_required
def vendor_acceptance_list(request):
    if request.user.profile.role != 'VENDOR':
        return redirect('admin_dashboard')
    
    pending_acceptances = ProductAcceptance.objects.filter(
        vendor=request.user,
        is_accepted=False
    ).select_related('product', 'product__category', 'vendor')
    
    return render(request, 'ecommerce/product_acceptance_list.html', {
        'pending_acceptances': pending_acceptances
    })

@require_POST
@login_required
def accept_product(request, acceptance_id):
    if request.user.profile.role != 'VENDOR':
        return redirect('admin_dashboard')
    
    acceptance = get_object_or_404(ProductAcceptance, id=acceptance_id, vendor=request.user)
    
    # Mark as accepted
    acceptance.is_accepted = True
    acceptance.accepted_at = timezone.now()
    acceptance.save()
    
    # Update product status if needed
    product = acceptance.product
    messages.success(request, f'Product "{product.name}" accepted successfully!')
    return redirect('vendor_acceptance_list')

@login_required
def edit_product_acceptance(request, acceptance_id):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    acceptance = get_object_or_404(ProductAcceptance, id=acceptance_id)
    if request.method == 'POST':
        form = ProductAcceptanceForm(request.POST, instance=acceptance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Acceptance updated successfully!')
            return redirect('product_acceptance_management')
    
    return render(request, 'admin/product_acceptance_form.html', {
        'form': ProductAcceptanceForm(instance=acceptance)
    })

@login_required
def sales_hub(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    # Filters
    order_filter = request.GET.get('order_id', '').strip()
    phone_filter = request.GET.get('phone', '').strip()
    status_filter = request.GET.get('status', '').strip()
    customer_status_filter = request.GET.get('customer_status', '').strip()

    # Get all verified/completed/processing orders for sales history
    sales_history = Order.objects.filter(
        status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'COMPLETED']
    ).order_by('-created_at')

    if order_filter:
        sales_history = sales_history.filter(order_number__icontains=order_filter)
    if phone_filter:
        sales_history = sales_history.filter(contact_phone__icontains=phone_filter)
    if status_filter:
        sales_history = sales_history.filter(status=status_filter)
    
    # Rejected orders (admin rejected)
    rejected_orders = Order.objects.filter(
        status='CANCELLED'
    ).order_by('-created_at')
    if order_filter:
        rejected_orders = rejected_orders.filter(order_number__icontains=order_filter)
    if phone_filter:
        rejected_orders = rejected_orders.filter(contact_phone__icontains=phone_filter)
    
    # Get unique customers with detailed stats and segmentation
    from django.db.models import Count, Sum, Avg, Max
    
    customers = Order.objects.filter(
        status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'COMPLETED']
    )
    if phone_filter:
        customers = customers.filter(contact_phone__icontains=phone_filter)

    customers = customers.values('contact_phone').annotate(
        contact_email=Max('contact_email'),
        guest_fullname=Max('guest_fullname'),
        order_count=Count('id'),
        total_spent=Sum('total_amount'),
        avg_order_value=Avg('total_amount'),
        max_order_value=Max('total_amount')
    ).order_by('-total_spent')
    
    # Process segments in memory
    for customer in customers:
        if customer['order_count'] >= 3:
            customer['segment_label'] = "Loyal Customer"
            customer['segment_class'] = "bg-blue-100 text-blue-700"
        elif customer['order_count'] == 1:
            customer['segment_label'] = "One-time Buyer"
            customer['segment_class'] = "bg-slate-100 text-slate-600"
        else:
            customer['segment_label'] = "Regular"
            customer['segment_class'] = "bg-indigo-100 text-indigo-600"
            
        # Highlight "Whales" (Not necessarily loyal, but huge orders)
        if customer['avg_order_value'] >= 150 or customer['max_order_value'] >= 200:
            customer['is_big_spender'] = True
    
    # Apply customer status filter after segmentation
    if customer_status_filter:
        customers = [c for c in customers if c.get('segment_label') == customer_status_filter]

    return render(request, 'admin/sales_hub.html', {
        'user': request.user,
        'sales_history': sales_history,
        'customers': customers,
        'rejected_orders': rejected_orders,
        'filters': {
            'order_id': order_filter,
            'phone': phone_filter,
            'status': status_filter,
            'customer_status': customer_status_filter
        }
    })

@login_required
def export_customers_csv(request):
    if request.user.profile.role != 'ADMIN':
        return redirect('vendor_dashboard')
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="dr_bile_customers.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Customer Name', 'Email Address', 'Phone Number', 'Order Count', 'Total Spent', 'Avg Order Value'])
    
    customers = Order.objects.filter(
        status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'COMPLETED']
    ).values('contact_phone').annotate(
        contact_email=Max('contact_email'),
        guest_fullname=Max('guest_fullname'),
        order_count=Count('id'),
        total_spent=Sum('total_amount'),
        avg_order_value=Avg('total_amount')
    ).order_by('-total_spent')
    
    for customer in customers:
        writer.writerow([
            customer['guest_fullname'] or "Registered User",
            customer['contact_email'],
            customer['contact_phone'] or "N/A",
            customer['order_count'],
            customer['total_spent'],
            round(customer['avg_order_value'], 2)
        ])
    
    return response

# Backup Management Views
@login_required
def backup_management(request):
    """Backup management page"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    return render(request, 'admin/backup_management.html')

@login_required
def export_backup(request):
    """Export all data as ZIP file"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    return export_all_data(request)

@login_required
def import_backup(request):
    """Import data from ZIP file"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    return import_all_data(request)

# Admin Vendor Sales Report Views
@login_required
def admin_vendor_verifications(request):
    """Admin vendor verification report with online vs offline comparison"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    # Get filter parameters
    vendor_filter = request.GET.get('vendor', '')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    
    # Base querysets
    online_sales = VendorCommission.objects.filter(
        commission_type='VERIFICATION'
    ).select_related('vendor', 'order', 'product')
    
    # Get vendor invoices (offline payments created by vendors)
    from finance.models import FinanceInvoice
    vendor_invoices = FinanceInvoice.objects.select_related('created_by').order_by('-created_at')
    
    # Apply filters
    if vendor_filter:
        online_sales = online_sales.filter(vendor__username__icontains=vendor_filter)
        vendor_invoices = vendor_invoices.filter(created_by__username__icontains=vendor_filter)
    
    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            online_sales = online_sales.filter(created_at__date__gte=start_date_obj)
            vendor_invoices = vendor_invoices.filter(created_at__date__gte=start_date_obj)
        except ValueError:
            pass
    
    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
            online_sales = online_sales.filter(created_at__date__lte=end_date_obj)
            vendor_invoices = vendor_invoices.filter(created_at__date__lte=end_date_obj)
        except ValueError:
            pass
    
    # Calculate online sales statistics
    online_total = online_sales.aggregate(
        total_amount=Sum('order__total_amount'),
        total_count=Count('id')
    )
    online_total_amount = online_total['total_amount'] or 0
    online_total_count = online_total['total_count'] or 0
    
    # Calculate vendor invoice statistics (offline payments)
    invoice_total = vendor_invoices.aggregate(
        total_amount=Sum('total'),
        total_count=Count('id')
    )
    invoice_total_amount = invoice_total['total_amount'] or 0
    invoice_total_count = invoice_total['total_count'] or 0
    
    # Group by vendor for detailed breakdown
    vendor_online_stats = online_sales.values('vendor__username').annotate(
        total_amount=Sum('order__total_amount'),
        total_count=Count('id'),
        avg_amount=Avg('order__total_amount')
    ).order_by('-total_amount')
    
    # Group vendor invoices by vendor for detailed breakdown  
    vendor_invoice_stats = vendor_invoices.values('created_by__username').annotate(
        total_amount=Sum('total'),
        total_count=Count('id'),
        avg_amount=Avg('total')
    ).order_by('-total_amount')
    
    return render(request, 'admin/vendor_verifications.html', {
        'online_sales': online_sales[:50],  # Limit to latest 50
        'online_total_amount': online_total_amount,
        'online_total_count': online_total_count,
        'vendor_online_stats': vendor_online_stats,
        'vendor_invoices': vendor_invoices[:50],
        'invoice_total_amount': invoice_total_amount,
        'invoice_total_count': invoice_total_count,
        'vendor_invoice_stats': vendor_invoice_stats,
        'vendors': User.objects.filter(profile__role='VENDOR'),
        'filters': {
            'vendor': vendor_filter,
            'start_date': start_date,
            'end_date': end_date
        }
    })

@login_required
def admin_sales_comparison(request):
    """Admin sales comparison page - online verified orders vs offline invoices"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    # Get filter parameters
    vendor_filter = request.GET.get('vendor', '')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    
    # Online sales (verified orders)
    verified_statuses = ['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']
    online_orders = Order.objects.filter(status__in=verified_statuses)
    online_items = OrderItem.objects.filter(order__status__in=verified_statuses)
    
    # Offline sales (vendor invoices created using payment form)
    from finance.models import FinanceInvoice
    offline_sales = FinanceInvoice.objects.select_related('created_by')
    
    # Apply filters
    if vendor_filter:
        # Filter online by vendor items (product/accessory vendor)
        online_orders = online_orders.filter(
            Q(items__product__vendor__username__icontains=vendor_filter) |
            Q(items__accessory__vendor__username__icontains=vendor_filter)
        ).distinct()
        online_items = online_items.filter(
            Q(product__vendor__username__icontains=vendor_filter) |
            Q(accessory__vendor__username__icontains=vendor_filter)
        )
        offline_sales = offline_sales.filter(created_by__username__icontains=vendor_filter)
    
    if start_date:
        try:
            start_date_obj = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
            online_orders = online_orders.filter(created_at__date__gte=start_date_obj)
            online_items = online_items.filter(order__created_at__date__gte=start_date_obj)
            offline_sales = offline_sales.filter(created_at__date__gte=start_date_obj)
        except ValueError:
            pass
    
    if end_date:
        try:
            end_date_obj = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
            online_orders = online_orders.filter(created_at__date__lte=end_date_obj)
            online_items = online_items.filter(order__created_at__date__lte=end_date_obj)
            offline_sales = offline_sales.filter(created_at__date__lte=end_date_obj)
        except ValueError:
            pass
    
    # Calculate online statistics
    online_line_total = ExpressionWrapper(
        F('price') * F('quantity'),
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )
    online_stats = online_items.aggregate(
        total_amount=Sum(online_line_total),
        total_count=Count('order', distinct=True),
    )
    
    # Calculate offline statistics
    offline_stats = offline_sales.aggregate(
        total_amount=Sum('total'),
        total_count=Count('id'),
    )
    
    # Group by user for comparison (include all users)
    vendor_comparison = []
    all_users = User.objects.all().select_related('profile')
    
    for user in all_users:
        user_online_items = online_items.filter(
            Q(product__vendor=user) | Q(accessory__vendor=user)
        )
        user_online_data = user_online_items.aggregate(
            total_amount=Sum(online_line_total),
            total_count=Count('order', distinct=True),
        )
        user_offline_data = offline_sales.filter(created_by=user).aggregate(
            total_amount=Sum('total'),
            total_count=Count('id')
        )
        
        online_amount = user_online_data['total_amount'] or 0
        online_count = user_online_data['total_count'] or 0
        offline_amount = user_offline_data['total_amount'] or 0
        offline_count = user_offline_data['total_count'] or 0
        total_amount = online_amount + offline_amount
        total_count = online_count + offline_count
        
        vendor_comparison.append({
            'vendor__username': user.username,
            'vendor__role': getattr(getattr(user, 'profile', None), 'role', '') or '',
            'online_amount': online_amount,
            'online_count': online_count,
            'offline_amount': offline_amount,
            'offline_count': offline_count,
            'total_amount': total_amount,
            'total_count': total_count,
            'online_percentage': (online_amount / total_amount * 100) if total_amount > 0 else 0,
            'offline_percentage': (offline_amount / total_amount * 100) if total_amount > 0 else 0
        })
    
    # Sort by total amount
    vendor_comparison.sort(key=lambda x: x['total_amount'], reverse=True)
    
    # Overall statistics
    total_online = online_stats['total_amount'] or 0
    total_offline = offline_stats['total_amount'] or 0
    total_combined = total_online + total_offline
    online_count = online_stats['total_count'] or 0
    offline_count = offline_stats['total_count'] or 0
    total_count = online_count + offline_count

    # Most-used channel (by count and by amount)
    most_used_by_count = 'Online' if online_count >= offline_count else 'Offline'
    most_used_by_amount = 'Online' if total_online >= total_offline else 'Offline'
    
    # Prepare data for charts
    chart_data = {
        'sales_comparison': {
            'labels': ['Online (Verified Orders)', 'Offline (Invoices)'],
            'amounts': [float(total_online), float(total_offline)],
            'counts': [online_count, offline_count]
        },
        'vendor_performance': [
            {
                'vendor': item['vendor__username'],
                'online': float(item['online_amount']),
                'offline': float(item['offline_amount']),
                'total': float(item['total_amount'])
            } for item in vendor_comparison[:10]  # Top 10 vendors
        ]
    }
    
    return render(request, 'admin/sales_comparison.html', {
        'vendor_comparison': vendor_comparison,
        'total_online': total_online,
        'total_offline': total_offline,
        'total_combined': total_combined,
        'online_count': online_count,
        'offline_count': offline_count,
        'total_count': total_count,
        'most_used_by_count': most_used_by_count,
        'most_used_by_amount': most_used_by_amount,
        'chart_data': json.dumps(chart_data),
        'vendors': User.objects.filter(profile__role='VENDOR'),
        'filters': {
            'vendor': vendor_filter,
            'start_date': start_date,
            'end_date': end_date
        }
    })

# Admin Commission Management Views
@login_required
def commission_management(request):
    """Admin commission management dashboard"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    # Get filter parameters
    status_filter = request.GET.get('status', '')
    vendor_filter = request.GET.get('vendor', '')
    type_filter = request.GET.get('type', '')
    
    # Base queryset
    commissions = VendorCommission.objects.all().select_related('vendor', 'product', 'order')
    
    # Apply filters
    if status_filter:
        commissions = commissions.filter(status=status_filter)
    if vendor_filter:
        commissions = commissions.filter(vendor__username__icontains=vendor_filter)
    if type_filter:
        commissions = commissions.filter(commission_type=type_filter)
    
    # Order by latest
    commissions = commissions.order_by('-created_at')
    
    # Statistics
    total_pending = commissions.filter(status='PENDING').count()
    total_approved = commissions.filter(status='APPROVED').count()
    total_paid = commissions.filter(status='PAID').count()
    
    total_pending_amount = commissions.filter(status='PENDING').aggregate(
        total=Sum('amount')
    )['total'] or 0
    
    total_approved_amount = commissions.filter(status='APPROVED').aggregate(
        total=Sum('amount')
    )['total'] or 0
    
    total_paid_amount = commissions.filter(status='PAID').aggregate(
        total=Sum('amount')
    )['total'] or 0
    
    # Vendor breakdown
    vendor_stats = commissions.values('vendor__username').annotate(
        total_commissions=Count('id'),
        total_amount=Sum('amount'),
        pending_amount=Sum('amount', filter=Q(status='PENDING')),
        approved_amount=Sum('amount', filter=Q(status='APPROVED')),
        paid_amount=Sum('amount', filter=Q(status='PAID'))
    ).order_by('-total_amount')
    
    return render(request, 'admin/commission_management.html', {
        'commissions': commissions[:50],  # Limit to latest 50
        'total_pending': total_pending,
        'total_approved': total_approved,
        'total_paid': total_paid,
        'total_pending_amount': total_pending_amount,
        'total_approved_amount': total_approved_amount,
        'total_paid_amount': total_paid_amount,
        'vendor_stats': vendor_stats,
        'filters': {
            'status': status_filter,
            'vendor': vendor_filter,
            'type': type_filter
        }
    })

@login_required
def approve_commission(request, commission_id):
    """Approve or reject a commission"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    commission = get_object_or_404(VendorCommission, id=commission_id)
    
    if commission.status != 'PENDING':
        messages.error(request, 'This commission cannot be processed.')
        return redirect('commission_management')
    
    # Calculate the expected commission amount
    from decimal import Decimal
    calculated_amount = (commission.sale_amount * commission.commission_rate / Decimal('100'))
    
    if request.method == 'POST':
        action = request.POST.get('action', 'approve')
        notes = request.POST.get('notes', '')
        
        try:
            # Update commission amount if provided
            commission_amount = request.POST.get('commission_amount')
            if commission_amount:
                commission.amount = Decimal(commission_amount)
            
            if action == 'approve':
                commission.status = 'APPROVED'
                commission.verified_by_admin = request.user
                commission.verified_at = timezone.now()
                commission.notes = notes
                commission.save()
                
                messages.success(request, f'Commission of ${commission.amount} for {commission.vendor.username} has been approved.')
            elif action == 'reject':
                commission.status = 'REJECTED'
                commission.verified_by_admin = request.user
                commission.verified_at = timezone.now()
                commission.notes = notes
                commission.save()
                
                messages.success(request, f'Commission for {commission.vendor.username} has been rejected.')
            
            return redirect('commission_management')
            
        except Exception as e:
            messages.error(request, f'Error processing commission: {str(e)}')
            return redirect('commission_management')
    
    return render(request, 'admin/approve_commission.html', {
        'commission': commission,
        'calculated_amount': calculated_amount
    })

@login_required
def mark_commission_paid(request, commission_id):
    """Mark a commission as paid"""
    if request.user.profile.role != 'ADMIN':
        messages.error(request, 'Access denied. Admin privileges required.')
        return redirect('admin_dashboard')
    
    commission = get_object_or_404(VendorCommission, id=commission_id)
    
    if commission.status != 'APPROVED':
        messages.error(request, 'This commission must be approved first.')
        return redirect('commission_management')
    
    if request.method == 'POST':
        commission.status = 'PAID'
        commission.save()
        
        messages.success(request, f'Commission of ${commission.amount} for {commission.vendor.username} marked as paid.')
        return redirect('commission_management')
    
    return render(request, 'admin/mark_commission_paid.html', {
        'commission': commission
    })

# Vendor Order Verification Views
@login_required
def vendor_order_verification(request):
    """Show all pending order verifications for vendors"""
    if request.user.profile.role != 'VENDOR':
        return redirect('dashboard_redirect')
    
    # Get ALL pending verification orders (like admin sees)
    vendor_orders = Order.objects.filter(
        status='PENDING_VERIFICATION'
    ).distinct().order_by('-created_at')
    
    # Exclude orders that have already been verified by any vendor
    vendor_orders = vendor_orders.exclude(
        verification__is_verified=True
    )
    
    # Handle search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        vendor_orders = vendor_orders.filter(
            Q(order_number__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(guest_fullname__icontains=search_query) |
            Q(guest_email__icontains=search_query) |
            Q(contact_phone__icontains=search_query) |
            Q(guest_phone__icontains=search_query)
        ).distinct().order_by('-created_at')
    
    # Get vendor's verified orders for reference
    verified_orders = Order.objects.filter(
        items__product__vendor=request.user,
        status__in=['VERIFIED', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']
    ).distinct().order_by('-updated_at')[:10]
    
    return render(request, 'ecommerce/vendor_order_verification.html', {
        'vendor_orders': vendor_orders,
        'verified_orders': verified_orders,
        'search_query': search_query
    })

@login_required
def vendor_order_search(request):
    """Search for ALL orders by order ID or customer information"""
    if request.user.profile.role != 'VENDOR':
        return redirect('dashboard_redirect')
    
    search_query = request.GET.get('search', '')
    orders = []
    
    if search_query:
        orders = Order.objects.filter(
            Q(order_number__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(guest_fullname__icontains=search_query) |
            Q(guest_email__icontains=search_query) |
            Q(contact_phone__icontains=search_query) |
            Q(guest_phone__icontains=search_query)
        ).select_related('user').prefetch_related('items__product', 'items__accessory').distinct().order_by('-created_at')
    
    return render(request, 'ecommerce/vendor_order_search.html', {
        'user': request.user,
        'orders': orders,
        'search_query': search_query
    })

@login_required
def vendor_verification_history(request):
    """Show vendor's verification history (verified and rejected orders)"""
    if request.user.profile.role != 'VENDOR':
        return redirect('dashboard_redirect')
    
    # Get orders verified by this vendor
    verified_orders = OrderVerification.objects.filter(
        verified_by=request.user,
        is_verified=True
    ).select_related('order', 'order__user').prefetch_related('order__items__product', 'order__items__accessory').order_by('-verified_at')
    
    # Get orders rejected by this vendor
    rejected_orders = OrderVerification.objects.filter(
        verified_by=request.user,
        is_verified=False,
        verified_at__isnull=False  # Only show actual rejections, not pending
    ).select_related('order', 'order__user').prefetch_related('order__items__product', 'order__items__accessory').order_by('-verified_at')
    
    return render(request, 'ecommerce/vendor_verification_history.html', {
        'user': request.user,
        'verified_orders': verified_orders,
        'rejected_orders': rejected_orders
    })

@login_required
def vendor_verify_order(request, order_id):
    """Allow vendor to verify any order"""
    if request.user.profile.role != 'VENDOR':
        return redirect('dashboard_redirect')
    
    order = get_object_or_404(Order, id=order_id)
    
    # Check if order is in pending verification status
    if order.status != 'PENDING_VERIFICATION':
        messages.error(request, 'This order cannot be verified at this time.')
        return redirect('vendor_order_verification')
    
    # Get or create verification record for display
    verification, created = OrderVerification.objects.get_or_create(
        order=order,
        defaults={
            'is_verified': False,
            'verified_by': None,
            'verified_at': None,
            'notes': ''
        }
    )
    
    if request.method == 'POST':
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')
        
        if action == 'verify':
            # Check if there's already an admin verification
            admin_verification = OrderVerification.objects.filter(order=order).first()
            
            if admin_verification and admin_verification.is_verified:
                messages.error(request, 'This order has already been verified by an admin.')
                return redirect('vendor_order_verification')
            
            # Create or update admin verification record with vendor as verifier
            verification, created = OrderVerification.objects.get_or_create(
                order=order,
                defaults={
                    'is_verified': True,
                    'verified_by': request.user,
                    'verified_at': timezone.now(),
                    'notes': f"Vendor verified: {notes}"
                }
            )
            
            if not created:
                verification.is_verified = True
                verification.verified_by = request.user
                verification.verified_at = timezone.now()
                verification.notes = f"Vendor verified: {notes}"
                verification.save()
            
            # Update order status to VERIFIED
            order.status = 'VERIFIED'
            order.save()
            
            # Deduct stock and increment sold count for ALL items in the order (products and accessories)
            print(f"DEBUG: Starting stock deduction for order {order.order_number}")
            try:
                for item in order.items.all():
                    print(f"DEBUG: Processing item {item.id} - Product: {item.product}, Accessory: {item.accessory}, Quantity: {item.quantity}")
                    
                    if item.product:
                        # Handle product stock deduction
                        product = item.product
                        print(f"DEBUG: Processing product - {product.name}, Quantity: {item.quantity}, Current Stock: {product.stock_quantity}")
                        
                        if product.stock_quantity >= item.quantity:
                            product.stock_quantity -= item.quantity
                            print(f"DEBUG: Product stock deducted to: {product.stock_quantity}")
                        else:
                            print(f"DEBUG: Insufficient product stock! Setting to 0. Was: {product.stock_quantity}, Requested: {item.quantity}")
                            product.stock_quantity = 0
                        
                        product.total_sold += item.quantity
                        print(f"DEBUG: Product total sold incremented to: {product.total_sold}")
                        product.save()
                        print(f"DEBUG: Product saved successfully")
                    
                    elif item.accessory:
                        # Handle accessory stock deduction
                        accessory = item.accessory
                        print(f"DEBUG: Processing accessory - {accessory.name}, Quantity: {item.quantity}, Current Stock: {accessory.stock_quantity}")
                        
                        if accessory.stock_quantity >= item.quantity:
                            accessory.stock_quantity -= item.quantity
                            print(f"DEBUG: Accessory stock deducted to: {accessory.stock_quantity}")
                        else:
                            print(f"DEBUG: Insufficient accessory stock! Setting to 0. Was: {accessory.stock_quantity}, Requested: {item.quantity}")
                            accessory.stock_quantity = 0
                        
                        accessory.total_sold += item.quantity
                        print(f"DEBUG: Accessory total sold incremented to: {accessory.total_sold}")
                        accessory.save()
                        print(f"DEBUG: Accessory saved successfully")
                    
                    else:
                        print(f"DEBUG: Item {item.id} has no product or accessory!")
                        
                print(f"DEBUG: Stock deduction completed for all items in order {order.order_number}")
            except Exception as e:
                print(f"ERROR: Stock deduction failed: {e}")
                import traceback
                traceback.print_exc()
            
            # Create acceptance records for products that don't already have one
            for item in order.items.all():
                if item.product:  # Only for products, not accessories
                    try:
                        ProductAcceptance.objects.get(product=item.product)
                        # Acceptance already exists, skip
                        print(f"ProductAcceptance already exists for product {item.product.name}")
                    except ProductAcceptance.DoesNotExist:
                        # Create new acceptance record
                        ProductAcceptance.objects.create(
                            product=item.product,
                            vendor=request.user,  # The vendor who verified it
                            is_accepted=False
                        )
                        print(f"Created ProductAcceptance for product {item.product.name}")
                    except Exception as e:
                        print(f"Error creating ProductAcceptance: {e}")
                        # Skip this item if there's an error
            
            # Create commission records for vendor who verified the order
            verification_commission_rate = Decimal('2.00')  # $2 per verification
            for item in order.items.all():
                commission = VendorCommission.objects.create(
                    vendor=request.user,  # Commission goes to vendor who verified
                    order=order,
                    product=item.product,
                    commission_type='VERIFICATION',
                    amount=verification_commission_rate,
                    commission_rate=Decimal('0.00'),  # Fixed amount per verification
                    sale_amount=item.get_total_price(),
                    notes=f"Commission for verifying order {order.order_number} - Product: {item.product.name}"
                )
            
            messages.success(request, f'Order {order.order_number} has been verified successfully! Stock quantities updated. Commission earned: ${verification_commission_rate * order.items.count():.2f}')
            
        elif action == 'reject':
            # Update order status to cancelled
            order.status = 'CANCELLED'
            order.save()
            
            # Create rejection record
            verification, created = OrderVerification.objects.get_or_create(
                order=order,
                defaults={
                    'is_verified': False,
                    'verified_by': request.user,
                    'verified_at': timezone.now(),
                    'notes': f"Vendor rejected: {notes}"
                }
            )
            
            if not created:
                verification.is_verified = False
                verification.verified_by = request.user
                verification.verified_at = timezone.now()
                verification.notes = f"Vendor rejected: {notes}"
                verification.save()
            
            messages.success(request, f'Order {order.order_number} has been rejected.')
        
        return redirect('vendor_order_verification')
    
    return render(request, 'ecommerce/vendor_verify_order.html', {
        'order': order,
        'verification': verification,
        'vendor_items': order.items.all()
    })

def accessory_detail(request, pk):
    """Dedicated accessory detail view"""
    try:
        accessory = Accessory.objects.get(pk=pk, is_active=True)
        context = {
            'accessory': accessory,
            'related_accessories': Accessory.objects.filter(accessory_type=accessory.accessory_type).exclude(pk=pk)[:4],
            'accessory_images': AccessoryImage.objects.filter(accessory=accessory),
            'is_liked': False,  # Add like functionality for accessories if needed
        }
        return render(request, 'ecommerce/accessory_detail.html', context)
    except Accessory.DoesNotExist:
        raise Http404("Accessory not found")
