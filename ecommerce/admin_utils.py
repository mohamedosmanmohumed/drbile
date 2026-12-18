import json
import zipfile
import io
import django
from django.http import HttpResponse, JsonResponse
from django.contrib import admin
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core import serializers
from django.db import models, transaction
from django.utils import timezone
from .models import *

def export_all_data(request):
    """
    Export all application data as a ZIP file
    
    INCLUDED MODELS:
    - Ecommerce: Profile, Category, Product, ProductImage, Accessory, AccessoryImage, 
                 Cart, CartItem, Order, OrderItem, Country, ExchangeRate, 
                 PaymentMethod, AdminContact, OrderVerification, ProductAcceptance, 
                 ProductLike, VendorCommission, ProductView, User
    - Finance: FinanceProductPricing, FinanceInvoice, FinanceInvoiceItem
    - Medical: OpticalReport
    
    Total: 18 models across 3 apps
    """
    if not request.user.is_authenticated or request.user.profile.role != 'ADMIN':
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    # Create in-memory ZIP file
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # Export all models data
        # Import models from all apps
        from finance.models import FinanceProductPricing, FinanceInvoice, FinanceInvoiceItem
        from medical.models import OpticalReport
        
        models_to_export = [
            # Ecommerce models
            Profile, Category, Product, ProductImage, Accessory, AccessoryImage, 
            Cart, CartItem, Order, OrderItem, Country, ExchangeRate, 
            PaymentMethod, AdminContact, OrderVerification, ProductAcceptance, 
            ProductLike, VendorCommission, ProductView, User,
            
            # Finance models
            FinanceProductPricing, FinanceInvoice, FinanceInvoiceItem,
            
            # Medical models
            OpticalReport
        ]
        
        for model in models_to_export:
            try:
                # Get all objects
                objects = model.objects.all()
                
                # Serialize to JSON
                serialized_data = serializers.serialize('json', objects)
                
                # Add to ZIP
                filename = f"{model.__name__.lower()}_data.json"
                zip_file.writestr(filename, serialized_data)
                
            except Exception as e:
                # Add error log to ZIP
                error_msg = f"Error exporting {model.__name__}: {str(e)}\n"
                zip_file.writestr(f"error_{model.__name__.lower()}.txt", error_msg)
        
        # Add metadata
        metadata = {
            'export_date': timezone.now().isoformat(),
            'exported_by': request.user.username,
            'total_models': len(models_to_export),
            'django_version': django.__version__,
        }
        zip_file.writestr('metadata.json', json.dumps(metadata, indent=2))
        
        # Add SQL dump
        try:
            sql_buffer = io.StringIO()
            call_command('dumpdata', stdout=sql_buffer)
            zip_file.writestr('full_dump.json', sql_buffer.getvalue())
        except:
            zip_file.writestr('sql_dump_error.txt', 'Could not generate SQL dump')
    
    # Prepare response
    zip_buffer.seek(0)
    response = HttpResponse(zip_buffer, content_type='application/zip')
    response['Content-Disposition'] = f'attachment; filename="dr_bile_backup_{timezone.now().strftime("%Y%m%d_%H%M%S")}.zip"'
    
    return response

def import_all_data(request):
    """Import data from a ZIP file"""
    if not request.user.is_authenticated or request.user.profile.role != 'ADMIN':
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    if request.method != 'POST' or 'backup_file' not in request.FILES:
        return JsonResponse({'error': 'No file uploaded'}, status=400)
    
    backup_file = request.FILES['backup_file']
    
    if not backup_file.name.endswith('.zip'):
        return JsonResponse({'error': 'Please upload a ZIP file'}, status=400)
    
    try:
        # Read ZIP file
        zip_buffer = io.BytesIO(backup_file.read())
        
        # Import models from all apps for import functionality
        from finance.models import FinanceProductPricing, FinanceInvoice, FinanceInvoiceItem
        from medical.models import OpticalReport
        
        # Create a mapping of model names to model classes
        model_mapping = {
            'profile': Profile,
            'category': Category,
            'product': Product,
            'productimage': ProductImage,
            'accessory': Accessory,
            'accessoryimage': AccessoryImage,
            'cart': Cart,
            'cartitem': CartItem,
            'order': Order,
            'orderitem': OrderItem,
            'country': Country,
            'exchangerate': ExchangeRate,
            'paymentmethod': PaymentMethod,
            'admincontact': AdminContact,
            'orderverification': OrderVerification,
            'productacceptance': ProductAcceptance,
            'productlike': ProductLike,
            'vendorcommission': VendorCommission,
            'productview': ProductView,
            'user': User,
            'financeproductpricing': FinanceProductPricing,
            'financeinvoice': FinanceInvoice,
            'financeinvoiceitem': FinanceInvoiceItem,
            'opticalreport': OpticalReport
        }
        
        with zipfile.ZipFile(zip_buffer, 'r') as zip_file:
            file_list = zip_file.namelist()
            results = []
            
            # Process each JSON file (ADD / MERGE data, do not delete existing)
            for filename in file_list:
                if filename.endswith('_data.json') and not filename.startswith('error_'):
                    try:
                        # Read and deserialize data
                        data = zip_file.read(filename).decode('utf-8')
                        
                        # Get model name from filename
                        model_name = filename.replace('_data.json', '').lower()
                        
                        # Find the model class using our mapping
                        model_class = model_mapping.get(model_name)
                        if not model_class:
                            results.append(f"Model {model_name} not found in mapping")
                            continue
                        
                        created_count = 0
                        # Deserialize and create objects
                        for obj in serializers.deserialize('json', data):
                            try:
                                obj.save()
                                created_count += 1
                            except Exception as e:
                                results.append(f"Error saving {model_name}: {str(e)}")
                        
                        results.append(f"Imported {created_count} {model_name} objects from {filename}")
                        
                    except Exception as e:
                        results.append(f"Error processing {filename}: {str(e)}")
            
            return JsonResponse({
                'success': True,
                'message': 'Import completed',
                'results': results
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error processing backup file: {str(e)}'
        }, status=400)
