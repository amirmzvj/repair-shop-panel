from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Workshop,Profile,Order

class TenantIsolationTests(TestCase):
    def setUp(self):
        self.w1=Workshop.objects.create(name="تعمیرگاه آریا")
        self.w2=Workshop.objects.create(name="تعمیرگاه پارس")
        self.u1=User.objects.create_user("aria",password="pass12345")
        self.u2=User.objects.create_user("pars",password="pass12345")
        Profile.objects.create(user=self.u1,workshop=self.w1)
        Profile.objects.create(user=self.u2,workshop=self.w2)
        self.o1=Order.objects.create(workshop=self.w1,customer_name="علی رضایی",customer_phone="09120000001",device="Galaxy A54",issue="شکستگی صفحه")
        self.o2=Order.objects.create(workshop=self.w2,customer_name="سارا محمدی",customer_phone="09120000002",device="iPhone 13",issue="باتری")
    def test_list_only_own_workshop(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"علی رضایی")
        self.assertNotContains(r,"سارا محمدی")
    def test_detail_other_workshop_is_404(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-detail",args=[self.o2.pk]))
        self.assertEqual(r.status_code,404)
    def test_cannot_change_other_workshop_status(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-detail",args=[self.o2.pk]),{"status":"ready"})
        self.assertEqual(r.status_code,404)
        self.o2.refresh_from_db(); self.assertEqual(self.o2.status,"received")
    def test_search_and_filter(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"Galaxy","status":"received"})
        self.assertContains(r,"علی رضایی")
        r=self.client.get(reverse("order-list"),{"status":"ready"})
        self.assertNotContains(r,"علی رضایی")
    def test_login_required(self):
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.status_code,302)
