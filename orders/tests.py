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
    def test_live_search_partial_returns_only_cards(self):
        Order.objects.create(workshop=self.w1,customer_name="زهرا احمدی",customer_phone="09120000005",device="Galaxy A55",issue="باتری")
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"زهرا","partial":"1"})
        self.assertContains(r,"زهرا احمدی")
        self.assertNotContains(r,"علی رضایی")
        # Fragment only: no full page chrome, JS swaps this into the list.
        self.assertNotContains(r,"سفارش‌های امروز")
        self.assertNotContains(r,"<html")
    def test_live_search_clearing_query_restores_all_own_orders(self):
        # The reported bug: deleting the search text must bring everyone
        # back without pressing the search button (empty q = all own orders).
        Order.objects.create(workshop=self.w1,customer_name="زهرا احمدی",customer_phone="09120000005",device="Galaxy A55",issue="باتری")
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"","partial":"1"},HTTP_X_LIVE_SEARCH="1")
        self.assertContains(r,"زهرا احمدی")
        self.assertContains(r,"علی رضایی")
        self.assertNotContains(r,"سارا محمدی")
    def test_live_search_keeps_status_filter_and_isolation(self):
        Order.objects.create(workshop=self.w1,customer_name="زهرا آماده",customer_phone="09120000006",device="iPhone 12",issue="صفحه",status=Order.Status.READY)
        Order.objects.create(workshop=self.w2,customer_name="زهرا دیگر",customer_phone="09120000007",device="iPhone 12",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"زهرا","status":"ready","partial":"1"})
        self.assertContains(r,"زهرا آماده")
        self.assertNotContains(r,"زهرا دیگر")
        r=self.client.get(reverse("order-list"),{"q":"زهرا","status":"received","partial":"1"})
        self.assertNotContains(r,"زهرا آماده")
    def test_live_search_persian_digits_phone(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"۰۹۱۲۰۰۰۰۰۰۱","partial":"1"})
        self.assertContains(r,"علی رضایی")
    def test_list_page_wires_live_search(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"data-live-search")
        self.assertContains(r,'id="order-search"')
        self.assertContains(r,'id="clear-search"')
        self.assertContains(r,'id="order-results"')
        self.assertContains(r,"orders/order-list.js")
        self.assertContains(r,'data-status="ready"')
    def test_live_search_login_required(self):
        r=self.client.get(reverse("order-list"),{"partial":"1"})
        self.assertEqual(r.status_code,302)
        self.assertIn(reverse("login"),r.url)
    def test_edit_order_form_prefilled_and_buttons(self):
        self.o1.estimated_cost=1800000; self.o1.save(update_fields=["estimated_cost"])
        self.client.force_login(self.u1)
        # No external edit button on the list cards: editing starts only
        # from «ویرایش اطلاعات» inside the order detail page.
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,reverse("order-update",args=[self.o1.pk]))
        self.assertNotContains(r,"✎ ویرایش")
        r=self.client.get(reverse("order-detail",args=[self.o1.pk]))
        self.assertContains(r,"ویرایش اطلاعات")
        self.assertContains(r,reverse("order-update",args=[self.o1.pk]))
        # No separate status-change UI on the detail page.
        self.assertNotContains(r,"تغییر وضعیت")
        self.assertNotContains(r,"ذخیره وضعیت")
        self.assertNotContains(r,'name="status"')
        r=self.client.get(reverse("order-update",args=[self.o1.pk]))
        self.assertContains(r,"ویرایش سفارش")
        # Status is changed inside this same edit form.
        self.assertContains(r,'name="status"')
        self.assertContains(r,'value="received" selected')
        self.assertContains(r,'value="علی رضایی"')
        self.assertContains(r,'value="09120000001"')
        self.assertContains(r,'value="Galaxy A54"')
        self.assertContains(r,"شکستگی صفحه")
        self.assertContains(r,'value="1800000"')
        self.assertNotContains(r,'name="workshop"')
    def test_edit_order_updates_all_fields_and_keeps_workshop(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-update",args=[self.o1.pk]),{
            "customer_name":"  علی   رضایی‌فر ",
            "customer_phone":"+98 912 000 0099",
            "device":"Galaxy A55",
            "issue":"تعویض صفحه و باتری",
            "estimated_cost":"3200000",
            "status":"ready",
            "workshop":str(self.w2.pk),
        })
        self.assertRedirects(r,reverse("order-detail",args=[self.o1.pk]))
        self.o1.refresh_from_db()
        self.assertEqual(self.o1.customer_name,"علی رضایی‌فر")
        self.assertEqual(self.o1.customer_phone,"09120000099")
        self.assertEqual(self.o1.device,"Galaxy A55")
        self.assertEqual(self.o1.issue,"تعویض صفحه و باتری")
        self.assertEqual(self.o1.estimated_cost,3200000)
        self.assertEqual(self.o1.status,"ready")
        self.assertEqual(self.o1.workshop,self.w1)
    def test_detail_post_does_not_change_status(self):
        # Status changes only via the edit form; posting status to the
        # detail page itself must have no effect.
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-detail",args=[self.o1.pk]),{"status":"ready"})
        self.assertEqual(r.status_code,200)
        self.o1.refresh_from_db(); self.assertEqual(self.o1.status,"received")
    def test_edit_other_workshop_order_is_404_get_and_post(self):
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-update",args=[self.o2.pk]))
        self.assertEqual(r.status_code,404)
        r=self.client.post(reverse("order-update",args=[self.o2.pk]),{
            "customer_name":"نفوذی","customer_phone":"09120000088","device":"Galaxy S24",
            "issue":"تغییر غیرمجاز","estimated_cost":"1","status":"delivered",
        })
        self.assertEqual(r.status_code,404)
        self.o2.refresh_from_db()
        self.assertEqual(self.o2.customer_name,"سارا محمدی")
        self.assertEqual(self.o2.customer_phone,"09120000002")
        self.assertEqual(self.o2.status,"received")
    def test_edit_order_validation_same_as_create(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-update",args=[self.o1.pk]),{
            "customer_name":"علی رضایی","customer_phone":"12345","device":"Galaxy A54",
            "issue":"شکستگی صفحه","estimated_cost":"-1000","status":"received",
        })
        self.assertEqual(r.status_code,200)
        self.assertContains(r,"شماره موبایل معتبر وارد کنید")
        self.assertContains(r,"مطمئن شوید این مقدار")
        self.o1.refresh_from_db()
        self.assertEqual(self.o1.customer_phone,"09120000001")
        self.assertEqual(self.o1.estimated_cost,0)
    def test_edit_order_login_required(self):
        r=self.client.get(reverse("order-update",args=[self.o1.pk]))
        self.assertEqual(r.status_code,302)
        self.assertIn(reverse("login"),r.url)
    def test_login_required(self):
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.status_code,302)
