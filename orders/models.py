from django.conf import settings
from django.db import models

class Workshop(models.Model):
    name=models.CharField("نام تعمیرگاه",max_length=120)
    city=models.CharField("شهر",max_length=80,default="تبریز")
    def __str__(self): return self.name

class Profile(models.Model):
    class Role(models.TextChoices):
        OWNER="owner","مدیر تعمیرگاه"
        STAFF="staff","تعمیرکار"
        VIEWER="viewer","فقط مشاهده"
    role=models.CharField("نقش",max_length=20,choices=Role.choices,default=Role.STAFF)
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="profile")
    workshop=models.ForeignKey(Workshop,on_delete=models.CASCADE,related_name="members")
    def __str__(self): return f"{self.user} @ {self.workshop}"

class Order(models.Model):
    class Status(models.TextChoices):
        RECEIVED="received","دریافت‌شده"
        REPAIRING="repairing","در حال تعمیر"
        READY="ready","آماده تحویل"
        DELIVERED="delivered","تحویل‌شده"
    workshop=models.ForeignKey(Workshop,on_delete=models.CASCADE,related_name="orders")
    customer_name=models.CharField("نام مشتری",max_length=120)
    customer_phone=models.CharField("شماره تماس",max_length=20)
    device=models.CharField("مدل گوشی",max_length=120)
    issue=models.TextField("ایراد گزارش‌شده")
    status=models.CharField("وضعیت",max_length=20,choices=Status.choices,default=Status.RECEIVED,db_index=True)
    estimated_cost=models.PositiveIntegerField("هزینه تقریبی (تومان)",default=0)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=["-created_at","-id"]
        indexes=[models.Index(fields=["workshop","status"],name="order_ws_status_idx"),models.Index(fields=["workshop","-created_at"],name="order_ws_created_idx")]
    def __str__(self): return f"#{self.pk} {self.customer_name} - {self.device}"

from django.core.cache import cache as _cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

@receiver([post_save, post_delete], sender=Order)
def _invalidate_counts(sender, instance, **kwargs):
    # Dashboard counts cache must never outlive the data it summarises,
    # whichever path changed the order (panel, admin, shell).
    _cache.delete(f"order-counts:{instance.workshop_id}")
