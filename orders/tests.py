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
    def test_dashboard_shows_delivered_count(self):
        Order.objects.create(workshop=self.w1,customer_name="رضا کریمی",customer_phone="09120000003",device="Redmi Note 12",issue="تعویض صفحه",status=Order.Status.DELIVERED)
        Order.objects.create(workshop=self.w2,customer_name="مشتری دیگر",customer_phone="09120000004",device="Galaxy S22",issue="باتری",status=Order.Status.DELIVERED)
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"<b>۱</b><span>تحویل‌شده</span>",html=True)
    def test_create_order_assigns_logged_in_users_workshop(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-create"),{
            "customer_name":"  مریم   احمدی ",
            "customer_phone":"۰۹۱۲ ۳۴۵ ۶۷۸۹",
            "device":"iPhone 14",
            "issue":"تعویض باتری",
            "estimated_cost":"2500000",
            "status":"repairing",
            # Forged tenant id must be ignored by the backend.
            "workshop":str(self.w2.pk),
        })
        order=Order.objects.get(customer_phone="09123456789")
        self.assertRedirects(r,reverse("order-detail",args=[order.pk]))
        self.assertEqual(order.workshop,self.w1)
        self.assertEqual(order.customer_name,"مریم احمدی")
        self.assertEqual(order.status,"repairing")
    def test_create_order_validation(self):
        self.client.force_login(self.u1)
        before=Order.objects.count()
        r=self.client.post(reverse("order-create"),{
            "customer_name":"مشتری تست",
            "customer_phone":"12345",
            "device":"Galaxy S23",
            "issue":"شارژ نمی‌شود",
            "estimated_cost":"-1000",
            "status":"received",
        })
        self.assertEqual(r.status_code,200)
        self.assertContains(r,"شماره موبایل معتبر وارد کنید")
        self.assertEqual(Order.objects.count(),before)
    def test_create_order_page_and_button(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"سفارش جدید")
        self.assertContains(r,reverse("order-create"))
        r=self.client.get(reverse("order-create"))
        self.assertContains(r,"ثبت سفارش جدید")
        self.assertContains(r,"نام مشتری")
        self.assertNotContains(r,'name="workshop"')
    def test_create_order_login_required(self):
        r=self.client.get(reverse("order-create"))
        self.assertEqual(r.status_code,302)
        self.assertIn(reverse("login"),r.url)
    def test_login_required(self):
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.status_code,302)
