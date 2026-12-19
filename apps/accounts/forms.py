from django import forms
from common.validators import PIN_REGEX
from apps.accounts.models import User
from apps.accounts.services import create_or_update_pin_user


class PinUserCreationForm(forms.ModelForm):
    pin = forms.CharField(
        label="4-Digit PIN",
        max_length=4,
        min_length=4,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={
                "maxlength": "4",
                "inputmode": "numeric",
                "autocomplete": "new-password",
                "placeholder": "4-digit numeric PIN",
            },
        ),
        help_text="Enter exactly 4 numeric digits (e.g., 1234).",
    )
    confirm_pin = forms.CharField(
        label="Confirm 4-Digit PIN",
        max_length=4,
        min_length=4,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={
                "maxlength": "4",
                "inputmode": "numeric",
                "autocomplete": "new-password",
                "placeholder": "Re-enter 4-digit PIN",
            },
        ),
        help_text="Enter the same 4-digit PIN for verification.",
    )

    class Meta:
        model = User
        fields = ("username", "display_name", "role", "is_active")

    def clean_pin(self):
        pin = (self.cleaned_data.get("pin") or "").strip()
        if not PIN_REGEX.match(pin):
            raise forms.ValidationError("PIN must be exactly 4 numeric digits (0-9).")
        return pin

    def clean(self):
        cleaned_data = super().clean()
        pin = cleaned_data.get("pin")
        confirm_pin = (cleaned_data.get("confirm_pin") or "").strip()
        if pin and confirm_pin != pin:
            self.add_error("confirm_pin", "The two 4-digit PINs do not match.")
        return cleaned_data

    def save(self, commit=True):
        if commit:
            return create_or_update_pin_user(
                username=self.cleaned_data["username"],
                role=self.cleaned_data["role"],
                pin=self.cleaned_data["pin"],
                display_name=self.cleaned_data.get("display_name", ""),
                is_active=self.cleaned_data.get("is_active", True),
            )
        user = super().save(commit=False)
        user.set_unusable_password()
        user.set_pin(self.cleaned_data["pin"])
        return user


class PinUserChangeForm(forms.ModelForm):
    new_pin = forms.CharField(
        label="4-Digit PIN",
        required=False,
        max_length=4,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={
                "maxlength": "4",
                "inputmode": "numeric",
                "autocomplete": "new-password",
                "placeholder": "Leave blank to keep existing PIN",
            },
        ),
        help_text="Optional: enter a new 4-digit numeric PIN to replace the existing PIN.",
    )
    confirm_new_pin = forms.CharField(
        label="Confirm 4-Digit PIN",
        required=False,
        max_length=4,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={
                "maxlength": "4",
                "inputmode": "numeric",
                "autocomplete": "new-password",
                "placeholder": "Re-enter new 4-digit PIN",
            },
        ),
    )

    class Meta:
        model = User
        fields = (
            "username",
            "display_name",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )

    def clean(self):
        cleaned_data = super().clean()
        new_pin = (cleaned_data.get("new_pin") or "").strip()
        confirm_new_pin = (cleaned_data.get("confirm_new_pin") or "").strip()

        if new_pin or confirm_new_pin:
            if not PIN_REGEX.match(new_pin):
                self.add_error("new_pin", "PIN must be exactly 4 numeric digits (0-9).")
            elif new_pin != confirm_new_pin:
                self.add_error("confirm_new_pin", "The two 4-digit PINs do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        new_pin = (self.cleaned_data.get("new_pin") or "").strip()
        if new_pin:
            user.set_pin(new_pin)
        if commit:
            user.save()
            self.save_m2m()
        return user
