"""Administrator applications, reviewed by the staff account configured at deployment."""
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import Profile

PENDING_GROUP = "Pending administrator applications"


def is_approver(user):
    """Only the active staff account named by STAFF_USERNAME may approve."""
    configured = os.environ.get("STAFF_USERNAME", "").strip()
    return bool(configured and user.is_authenticated and user.is_active and user.is_staff
                and user.username.casefold() == configured.casefold())


def register_admin(request):
    if request.user.is_authenticated:
        messages.info(request, "Sign out before requesting a separate administrator account.")
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save(commit=False)
            user.is_active = False
            user.save()
            Profile.objects.create(user=user, phone=form.cleaned_data.get("phone", ""))
            group, _ = Group.objects.get_or_create(name=PENDING_GROUP)
            user.groups.add(group)
        messages.success(request, "Your administrator request was submitted. The store administrator must approve it before you can sign in.")
        return redirect("login")
    return render(request, "registration/admin_register.html", {"form": form})


@login_required
def applications(request):
    if not is_approver(request.user):
        return HttpResponseForbidden("Only the designated store administrator may review administrator requests.")
    applicants = User.objects.filter(groups__name=PENDING_GROUP, is_active=False, is_staff=False).order_by("date_joined")
    from .staff import render_staff
    return render_staff(request, "store/staff_applications.html", "applications", applicants=applicants)


@login_required
@require_POST
def approve(request, pk):
    if not is_approver(request.user):
        return HttpResponseForbidden("Only the designated store administrator may approve administrator requests.")
    with transaction.atomic():
        user = get_object_or_404(User.objects.select_for_update(),
                                 pk=pk, groups__name=PENDING_GROUP, is_active=False, is_staff=False)
        user.is_active = True
        user.is_staff = True
        user.save(update_fields=["is_active", "is_staff"])
        user.groups.remove(Group.objects.get(name=PENDING_GROUP))
    messages.success(request, f"Administrator access approved for {user.username}.")
    return redirect("staff_applications")
