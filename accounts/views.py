from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    login,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView

from movies.models import WatchlistItem

from .forms import (
    CustomRegistrationForm,
    EditEmailForm,
    EditProfilePictureForm,
)
from .models import Profile



class RegisterView(CreateView):
    form_class = CustomRegistrationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save()

        except IntegrityError as exc:
            cause = getattr(exc, "__cause__", None)
            diag = getattr(cause, "diag", None)
            constraint_name = getattr(
                diag,
                "constraint_name",
                None,
            )

            # Check if the database error came from a duplicate email.
            is_duplicate_email = (
                constraint_name
                == "unique_auth_user_email_ci"
                or "unique_auth_user_email_ci"
                in str(exc)
            )

            if not is_duplicate_email:
                raise

            form.add_error(
                "email",
                "An account with this email already exists.",
            )
            return self.form_invalid(form)

        authenticated_user = authenticate(
            request=self.request,
            username=self.object.username,
            password=form.cleaned_data["password1"],
        )

        if authenticated_user is not None:
            login(
                self.request,
                authenticated_user,
            )

        return HttpResponseRedirect(
            self.get_success_url()
        )


class HomeView(TemplateView):
    template_name = "accounts/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            **kwargs
        )

        if self.request.user.is_authenticated:
            context["watchlist_items"] = (
                WatchlistItem.objects
                .filter(
                    user=self.request.user
                )
                .select_related("movie")
                .order_by("-added_at")
            )
        else:
            context["watchlist_items"] = (
                WatchlistItem.objects.none()
            )

        return context


@login_required
def edit_account_view(request):
    """Display the hub listing editable account details."""
    return render(
        request,
        "accounts/edit_account.html",
    )


@login_required
def edit_email_view(request):
    """Allow a user to update their email."""
    if request.method == "POST":
        form = EditEmailForm(
            request.POST,
            instance=request.user,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Email updated successfully.",
            )

            return redirect(
                "edit_account"
            )
    else:
        form = EditEmailForm(
            instance=request.user
        )

    return render(
        request,
        "accounts/edit_email.html",
        {
            "form": form,
        },
    )

@login_required(login_url="login")
@require_safe
@never_cache
def profile_picture_view(request):
    """Serve the signed-in user's profile picture."""
    profile = get_object_or_404(Profile, user=request.user)
    picture = profile.profile_picture

    if not picture:
        raise Http404("No profile picture uploaded.")

    try:
        image = picture.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Profile picture file is missing.") from exc

    response = FileResponse(image)
    response["X-Content-Type-Options"] = "nosniff"
    return response



@login_required
def edit_profile_picture_view(request):
    """Allow a user to upload or replace their profile picture."""
    profile, _ = Profile.objects.get_or_create(
        user=request.user
    )

    if request.method == "POST":
        old_picture_name = profile.profile_picture.name

        form = EditProfilePictureForm(
            request.POST,
            request.FILES,
            instance=profile,
        )

        if form.is_valid():
            form.save()

            if (
                old_picture_name
                and old_picture_name != profile.profile_picture.name
            ):
                profile.profile_picture.storage.delete(
                    old_picture_name
                )

            messages.success(
                request,
                "Profile picture updated successfully.",
            )

            return redirect(
                "edit_account"
            )
    else:
        form = EditProfilePictureForm(
            instance=profile
        )

    return render(
        request,
        "accounts/edit_profile_picture.html",
        {
            "form": form,
            "profile": profile,
        },
    )


@login_required
def edit_password_view(request):
    """Allow a user to change their password without logging out."""
    if request.method == "POST":
        form = PasswordChangeForm(
            request.user,
            request.POST,
        )

        if form.is_valid():
            user = form.save()

            update_session_auth_hash(
                request,
                user,
            )

            messages.success(
                request,
                "Password updated successfully.",
            )

            return redirect(
                "edit_account"
            )
    else:
        form = PasswordChangeForm(
            request.user
        )

    return render(
        request,
        "accounts/edit_password.html",
        {
            "form": form,
        },
    )
