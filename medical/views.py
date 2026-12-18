from django.shortcuts import render, redirect, get_object_or_404

from django.contrib.auth.decorators import login_required

from django.db import models

from .models import OpticalReport

from datetime import date, timedelta



@login_required

def create_optical_report(request):

    """Create optical report - accessible by admin and vendors"""

    if request.user.profile.role not in ['ADMIN', 'VENDOR']:

        return redirect('dashboard_redirect')

    

    if request.method == "POST":

        # Pulling data from the POST request

        report = OpticalReport(

            full_name=request.POST.get('full_name'),

            phone_number=request.POST.get('phone_number'),

            od_sphere=request.POST.get('od_sphere'),

            od_cylinder=request.POST.get('od_cylinder') or 0,

            od_axis=request.POST.get('od_axis') or None,

            os_sphere=request.POST.get('os_sphere'),

            os_cylinder=request.POST.get('os_cylinder') or 0,

            os_axis=request.POST.get('os_axis') or None,

            add_power=request.POST.get('add_power') or 0,

            pupillary_distance=request.POST.get('pd'), # PD from form maps to pupillary_distance in model

            reminder_date=request.POST.get('reminder_date') or (date.today() + timedelta(days=365))

        )

        report.save()

        return redirect('report_success') # Redirect after saving

        

    # Route to different templates based on user role

    if request.user.profile.role == 'ADMIN':

        return render(request, 'medical/admin_optical_form_with_sidebar.html')

    else:  # VENDOR

        return render(request, 'medical/vendor_optical_form_with_sidebar.html')



@login_required

def optical_report_list(request):

    """List all optical reports - accessible by admin and vendors"""

    if request.user.profile.role not in ['ADMIN', 'VENDOR']:

        return redirect('dashboard_redirect')

    

    reports = OpticalReport.objects.all().order_by('-date_created')

    

    # Simple search filter

    search_query = request.GET.get('search')

    if search_query:

        reports = reports.filter(

            models.Q(full_name__icontains=search_query) | 

            models.Q(phone_number__icontains=search_query)

        )

    

    # Route to different templates based on user role

    if request.user.profile.role == 'ADMIN':

        return render(request, 'medical/admin_report_list_with_sidebar.html', {'reports': reports})

    else:  # VENDOR

        return render(request, 'medical/vendor_report_list_with_sidebar.html', {'reports': reports})



@login_required

def report_success(request):

    """Success page after creating report"""

    if request.user.profile.role not in ['ADMIN', 'VENDOR']:

        return redirect('dashboard_redirect')

    

    # Route to different templates based on user role

    if request.user.profile.role == 'ADMIN':

        return render(request, 'medical/admin_success_with_sidebar.html')

    else:  # VENDOR

        return render(request, 'medical/vendor_success_with_sidebar.html')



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

def edit_optical_report(request, report_id):

    """Edit optical report - accessible by admin and vendors"""

    if request.user.profile.role not in ['ADMIN', 'VENDOR']:

        return redirect('dashboard_redirect')

    

    report = get_object_or_404(OpticalReport, id=report_id)

    

    if request.method == "POST":

        # Update report data

        report.full_name = request.POST.get('full_name')

        report.phone_number = request.POST.get('phone_number')

        report.od_sphere = request.POST.get('od_sphere')

        report.od_cylinder = request.POST.get('od_cylinder') or 0

        report.od_axis = request.POST.get('od_axis') or None

        report.os_sphere = request.POST.get('os_sphere')

        report.os_cylinder = request.POST.get('os_cylinder') or 0

        report.os_axis = request.POST.get('os_axis') or None

        report.add_power = request.POST.get('add_power') or 0

        report.pupillary_distance = request.POST.get('pd')

        report.reminder_date = request.POST.get('reminder_date') or None

        report.save()

        return redirect('optical_report_list')

    

    # Route to different templates based on user role

    if request.user.profile.role == 'ADMIN':

        return render(request, 'medical/admin_edit_form_with_sidebar.html', {'report': report})

    else:  # VENDOR

        return render(request, 'medical/vendor_edit_form_with_sidebar.html', {'report': report})



@login_required

def delete_optical_report(request, report_id):

    """Delete optical report - admin only"""

    if request.user.profile.role != 'ADMIN':

        return redirect('dashboard_redirect')

    

    report = get_object_or_404(OpticalReport, id=report_id)

    

    if request.method == "POST":

        report.delete()

        return redirect('optical_report_list')

    

    return render(request, 'medical/admin_delete_confirm_with_sidebar.html', {'report': report})



@login_required

def print_optical_report(request, report_id):

    """Print optical report - accessible by admin and vendors"""

    if request.user.profile.role not in ['ADMIN', 'VENDOR']:

        return redirect('dashboard_redirect')

    

    report = get_object_or_404(OpticalReport, id=report_id)
    from ecommerce.models import AdminContact
    admin_contacts = AdminContact.objects.filter(is_active=True).order_by('contact_type', 'name')

    

    # Route to different templates based on user role (but print uses same template for both)

    return render(request, 'medical/printable_report.html', {
        'report': report,
        'admin_contacts': admin_contacts,
    })

