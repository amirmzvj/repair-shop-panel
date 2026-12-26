import re

from django import forms

from .models import Order


PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


class OrderCreateForm(forms.ModelForm):
    """Create an order without ever accepting a workshop from the browser.

    The workshop is deliberately absent from this form. The view assigns it
    from ``request.user.profile.workshop`` after validation, so a forged
    ``workshop`` value in POST data cannot move an order to another tenant.
    """

    class Meta:
        model = Order
        fields = [
            "customer_name",
            "customer_phone",
            "device",
            "issue",
            "estimated_cost",
            "status",
        ]
        widgets = {
            "customer_name": forms.TextInput(
                attrs={"autocomplete": "name", "placeholder": "مثلاً علی رضایی"}
            ),
            "customer_phone": forms.TextInput(
                attrs={
                    "autocomplete": "tel",
                    "inputmode": "tel",
                    "dir": "ltr",
                    "placeholder": "09123456789",
                }
            ),
            "device": forms.TextInput(
                attrs={"dir": "ltr", "placeholder": "مثلاً Galaxy A54 یا iPhone 13"}
            ),
            "issue": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "ایرادی که مشتری گزارش کرده را بنویسید…",
                }
            ),
            "estimated_cost": forms.NumberInput(
                attrs={"inputmode": "numeric", "min": 0, "step": 1000, "placeholder": "0"}
            ),
            "status": forms.Select(),
        }
        help_texts = {
            "customer_phone": "شماره موبایل ۱۱ رقمی با ۰۹ شروع شود.",
            "estimated_cost": "به تومان؛ اگر هنوز مشخص نیست، صفر بگذارید.",
        }

    def clean_customer_name(self):
        return " ".join(self.cleaned_data["customer_name"].split())

    def clean_device(self):
        return " ".join(self.cleaned_data["device"].split())

    def clean_issue(self):
        return self.cleaned_data["issue"].strip()

    def clean_customer_phone(self):
        phone = self.cleaned_data["customer_phone"].translate(PERSIAN_DIGITS)
        phone = re.sub(r"[\s\-()]", "", phone)
        if phone.startswith("+98"):
            phone = "0" + phone[3:]
        elif phone.startswith("98") and len(phone) == 12:
            phone = "0" + phone[2:]
        if not re.fullmatch(r"09\d{9}", phone):
            raise forms.ValidationError("شماره موبایل معتبر وارد کنید؛ مثل 09123456789.")
        return phone

    def clean_estimated_cost(self):
        cost = self.cleaned_data["estimated_cost"]
        if cost is None:
            return 0
        if cost < 0:
            raise forms.ValidationError("هزینه تقریبی نمی‌تواند منفی باشد.")
        return cost
