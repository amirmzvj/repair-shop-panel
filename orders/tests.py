from pathlib import Path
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
    def test_name_search_matches_token_start_only(self):
        # Amir's example: «ر» finds رضازاده (surname starts with ر) but
        # must not find مریم کریمی, where ر is only in the middle.
        Order.objects.create(workshop=self.w1,customer_name="علی رضازاده",customer_phone="09120000011",device="Galaxy A54",issue="صفحه")
        Order.objects.create(workshop=self.w1,customer_name="مریم کریمی",customer_phone="09120000012",device="iPhone 13",issue="باتری")
        Order.objects.create(workshop=self.w1,customer_name="رضا احمدی",customer_phone="09120000013",device="Redmi 12",issue="شارژ")
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"),{"q":"ر","partial":"1"})
        self.assertContains(r,"علی رضازاده")
        self.assertContains(r,"رضا احمدی")
        self.assertNotContains(r,"مریم کریمی")
        # Surname start works, middle-of-surname does not.
        r=self.client.get(reverse("order-list"),{"q":"کر","partial":"1"})
        self.assertContains(r,"مریم کریمی")
        r=self.client.get(reverse("order-list"),{"q":"ریمی","partial":"1"})
        self.assertNotContains(r,"مریم کریمی")
        r=self.client.get(reverse("order-list"),{"q":"ریم","partial":"1"})
        self.assertNotContains(r,"مریم کریمی")
        # First-name start works.
        r=self.client.get(reverse("order-list"),{"q":"مری","partial":"1"})
        self.assertContains(r,"مریم کریمی")
    def test_name_search_persian_normalisation_and_zwnj(self):
        Order.objects.create(workshop=self.w1,customer_name="علی رضا‌زاده",customer_phone="09120000014",device="Galaxy A54",issue="صفحه")
        Order.objects.create(workshop=self.w1,customer_name="مریم کریمی",customer_phone="09120000015",device="iPhone 13",issue="باتری")
        self.client.force_login(self.u1)
        # Arabic ك/ي spelling still finds کریمی from its start.
        r=self.client.get(reverse("order-list"),{"q":"كري","partial":"1"})
        self.assertContains(r,"مریم کریمی")
        # Joined spelling finds the ZWNJ surname; second part start too.
        for q in ("رضازاده","رضا زاده","زاده","ز"):
            r=self.client.get(reverse("order-list"),{"q":q,"partial":"1"})
            self.assertContains(r,"علی رضا‌زاده",msg_prefix=q)
        # But a middle fragment still does not.
        r=self.client.get(reverse("order-list"),{"q":"ضاز","partial":"1"})
        self.assertNotContains(r,"علی رضا‌زاده")
    def test_device_and_phone_search_still_sensible(self):
        self.client.force_login(self.u1)
        # Device token prefix, not buried letters.
        r=self.client.get(reverse("order-list"),{"q":"gal","partial":"1"})
        self.assertContains(r,"علی رضایی")
        r=self.client.get(reverse("order-list"),{"q":"alaxy","partial":"1"})
        self.assertNotContains(r,"علی رضایی")
        # Partial phone (last digits) still works.
        r=self.client.get(reverse("order-list"),{"q":"000001","partial":"1"})
        self.assertContains(r,"علی رضایی")
    def test_dashboard_shows_delivered_count(self):
        Order.objects.create(workshop=self.w1,customer_name="رضا کریمی",customer_phone="09120000003",device="Redmi Note 12",issue="تعویض صفحه",status=Order.Status.DELIVERED)
        Order.objects.create(workshop=self.w2,customer_name="مشتری دیگر",customer_phone="09120000004",device="Galaxy S22",issue="باتری",status=Order.Status.DELIVERED)
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"<b>۱</b><span>تحویل‌شده</span>",html=True)
        # All-orders stats card is a clickable filter that clears status.
        self.assertContains(r,'class="stat on" data-status=""')
        r=self.client.get(reverse("order-list"),{"status":"ready"})
        self.assertContains(r,'class="stat " data-status=""')
        self.assertContains(r,'class="stat on" data-status="ready"')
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
    def test_detail_page_only_status_change_no_edit_ui(self):
        # Employer spec: three pages; the order page only changes status.
        # There is no edit-information UI or route anywhere.
        self.client.force_login(self.u1)
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,"ویرایش")
        self.assertNotContains(r,"سفارش جدید")
        self.assertNotContains(r,"/orders/new/")
        self.assertNotContains(r,f"/orders/{self.o1.pk}/edit/")
        r=self.client.get(reverse("order-detail",args=[self.o1.pk]))
        self.assertContains(r,"تغییر وضعیت")
        self.assertContains(r,"ذخیره وضعیت")
        self.assertContains(r,'name="status"')
        self.assertContains(r,'value="received" selected')
        self.assertNotContains(r,"ویرایش")
        r=self.client.get("/orders/new/")
        self.assertEqual(r.status_code,404)
        r=self.client.post("/orders/new/",{"customer_name":"x"})
        self.assertEqual(r.status_code,404)
        r=self.client.get(f"/orders/{self.o1.pk}/edit/")
        self.assertEqual(r.status_code,404)
        r=self.client.post(f"/orders/{self.o1.pk}/edit/",{"status":"ready"})
        self.assertEqual(r.status_code,404)
        self.o1.refresh_from_db(); self.assertEqual(self.o1.status,"received")
    def test_detail_post_changes_only_status(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-detail",args=[self.o1.pk]),{
            "status":"ready",
            # Forged extra fields must be ignored: detail changes status only.
            "customer_name":"نام جعلی","customer_phone":"09120000088",
            "device":"Galaxy S24","issue":"تغییر غیرمجاز",
            "estimated_cost":"1","workshop":str(self.w2.pk),
        })
        self.assertRedirects(r,reverse("order-detail",args=[self.o1.pk]))
        self.o1.refresh_from_db()
        self.assertEqual(self.o1.status,"ready")
        self.assertEqual(self.o1.customer_name,"علی رضایی")
        self.assertEqual(self.o1.customer_phone,"09120000001")
        self.assertEqual(self.o1.device,"Galaxy A54")
        self.assertEqual(self.o1.issue,"شکستگی صفحه")
        self.assertEqual(self.o1.estimated_cost,0)
        self.assertEqual(self.o1.workshop,self.w1)
    def test_detail_post_invalid_status_rejected(self):
        self.client.force_login(self.u1)
        r=self.client.post(reverse("order-detail",args=[self.o1.pk]),{"status":"bogus"})
        self.assertEqual(r.status_code,200)
        self.assertContains(r,"وضعیت معتبر انتخاب کنید")
        self.o1.refresh_from_db(); self.assertEqual(self.o1.status,"received")
    def test_detail_status_change_login_required(self):
        r=self.client.post(reverse("order-detail",args=[self.o1.pk]),{"status":"ready"})
        self.assertEqual(r.status_code,302)
        self.assertIn(reverse("login"),r.url)
        self.o1.refresh_from_db(); self.assertEqual(self.o1.status,"received")
    def test_login_required(self):
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.status_code,302)

class SkillsPassTests(TestCase):
    def test_security_headers_and_noindex(self):
        r=self.client.get(reverse("login"))
        self.assertIn("default-src 'self'",r.headers.get("Content-Security-Policy",""))
        self.assertEqual(r.headers.get("X-Frame-Options"),"DENY")
        self.assertContains(r,'name="robots" content="noindex,nofollow"')
    def test_healthz(self):
        r=self.client.get(reverse("healthz")); self.assertEqual(r.status_code,200); self.assertEqual(r.json()["status"],"ok")

class BeautySkillsTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Workshop,Profile,Order
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria2",password="x")
        Profile.objects.create(user=u,workshop=w)
        Order.objects.create(workshop=w,customer_name="زهرا",customer_phone="09120000001",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_svg_icons_brand_and_no_emoji_ui(self):
        r=self.client.get(reverse("order-list")); html=r.content.decode()
        self.assertContains(r,'class="brand-mark"'); self.assertContains(r,'class="bottom-nav"')
        self.assertContains(r,'manifest.webmanifest')
        for emoji in ["🔧","🪛","📱","🔔","✅"]:
            self.assertNotIn(emoji,html)
    def test_manifest_static_exists(self):
        from django.contrib.staticfiles import finders
        self.assertTrue(finders.find("orders/manifest.webmanifest"))
        self.assertTrue(finders.find("orders/favicon.svg"))

class BeautySkillsV12Tests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Workshop,Profile,Order
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria3",password="x")
        Profile.objects.create(user=u,workshop=w)
        Order.objects.create(workshop=w,customer_name="زهرا",customer_phone="09120000001",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_dashboard_decluttered_bench_on_login(self):
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,'iso-bench'); self.assertNotContains(r,'class="dist"')
        self.assertNotContains(r,'توزیع وضعیت سفارش‌ها')
        self.assertNotContains(r,'class="pipeline"'); self.assertNotContains(r,'ready-alert')
        self.client.logout()
        r=self.client.get(reverse("login"))
        self.assertContains(r,'iso-bench')
        self.assertNotContains(r,"سفارش جدید"); self.assertNotContains(r,"ویرایش")
    def test_login_password_toggle_and_username_preserved(self):
        self.client.logout()
        r=self.client.post(reverse("login"),{"username":"aria3","password":"wrong"})
        self.assertContains(r,'id="pw-toggle"'); self.assertContains(r,'value="aria3"')
        self.assertContains(r,"orders/ui.js")

class BeautySkillsV13Tests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Workshop,Profile,Order
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria4",password="x")
        Profile.objects.create(user=u,workshop=w)
        Order.objects.create(workshop=w,customer_name="مریم کریمی",customer_phone="09120000002",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_detailed_workbench_theme_and_empty_state(self):
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,'iso-bench')
        self.assertContains(r,'id="theme-toggle"')
        self.assertContains(r,"orders/ui.js")
        self.assertNotContains(r,"سفارش جدید"); self.assertNotContains(r,"ویرایش")
        r=self.client.get(reverse("order-list")+"?q=ر&partial=1")
        self.assertContains(r,"سفارشی پیدا نشد")
        self.assertContains(r,"data-clear-filters")
        self.assertNotContains(r,"مریم کریمی")

class SpecialSkillsV14Tests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Workshop,Profile,Order
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria5",password="x")
        Profile.objects.create(user=u,workshop=w)
        Order.objects.create(workshop=w,customer_name="مریم کریمی",customer_phone="09120000002",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_special_skills_markup_and_spec_preserved(self):
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,'class="sparks"'); self.assertContains(r,'class="giant-title"')
        self.assertNotContains(r,'data-tilt'); self.assertContains(r,'class="magnetic"')
        self.assertNotContains(r,'class="accent-picker"'); self.assertNotContains(r,'data-accent')
        self.assertNotContains(r,"سفارش جدید"); self.assertNotContains(r,"ویرایش")
        r=self.client.get(reverse("order-list")+"?q=ر&partial=1")
        self.assertNotContains(r,"مریم کریمی")

class CleanerHeaderRealisticBenchV15Tests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from .models import Workshop,Profile,Order
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria6",password="x")
        Profile.objects.create(user=u,workshop=w)
        Order.objects.create(workshop=w,customer_name="مریم کریمی",customer_phone="09120000002",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_no_accent_controls_or_backend_note_and_richer_scene(self):
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,"accent-picker"); self.assertNotContains(r,"data-accent")
        self.assertNotContains(r,"فقط سفارش‌های"); self.assertNotContains(r,"این محدودیت در بک‌اند اعمال می‌شود")
        for marker in ('id="wbMicroscope"','id="wbOpenedPhone"','id="wbSolderStation"','id="wbMultimeter"'):
            self.assertNotContains(r,marker)
        self.client.logout()
        r=self.client.get(reverse("login"))
        for marker in ('id="wbMicroscope"','id="wbOpenedPhone"','id="wbSolderStation"','id="wbMultimeter"'):
            self.assertContains(r,marker)
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username="aria6"))
        self.assertNotContains(r,"سفارش جدید"); self.assertNotContains(r,"ویرایش")
        r=self.client.get(reverse("order-list")+"?q=ر&partial=1")
        self.assertNotContains(r,"مریم کریمی")


class EngineeringSkillsV16Tests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        from .models import Workshop,Profile,Order
        cache.clear()
        w=Workshop.objects.create(name="تعمیرگاه آریا"); u=User.objects.create_user("aria7",password="<redacted>")
        Profile.objects.create(user=u,workshop=w)
        self.order=Order.objects.create(workshop=w,customer_name="مریم کریمی",customer_phone="09120000002",device="Galaxy A54",issue="صفحه",status=Order.Status.READY)
        self.client.force_login(u)
    def test_status_change_audited_and_counts_cache_invalidated(self):
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.context["counts"].get("ready"),1)
        with self.assertLogs("orders.audit",level="INFO") as logs:
            self.client.post(reverse("order-detail",args=[self.order.pk]),{"status":"delivered"})
        self.assertTrue(any("status_change" in line and "ready->delivered" in line for line in logs.output))
        self.assertFalse(any("مریم" in line or "0912" in line for line in logs.output))
        r=self.client.get(reverse("order-list"))
        self.assertEqual(r.context["counts"].get("delivered"),1)
        self.assertNotIn("ready",r.context["counts"])
    def test_backup_command_creates_verified_sqlite(self):
        import sqlite3, tempfile
        from pathlib import Path
        from django.core.management import call_command
        with tempfile.TemporaryDirectory() as tmp:
            # Test DB is in-memory; point the command at a real temp file DB.
            from django.conf import settings
            from django.test import override_settings
            src=Path(tmp)/"src.sqlite3"
            c=sqlite3.connect(src); c.execute("CREATE TABLE t (id INTEGER)"); c.commit(); c.close()
            dbs={k:dict(v) for k,v in settings.DATABASES.items()}; dbs["default"]["NAME"]=str(src)
            with override_settings(DATABASES=dbs):
                call_command("backup_db",output=tmp,keep=3)
            files=list(Path(tmp).glob("db-*.sqlite3"))
            self.assertEqual(len(files),1)
            conn=sqlite3.connect(files[0])
            try:
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            finally:
                conn.close()
    def test_spec_preserved_no_create_edit_or_color_controls(self):
        r=self.client.get(reverse("order-list"))
        self.assertNotContains(r,"سفارش جدید"); self.assertNotContains(r,"ویرایش")
        self.assertNotContains(r,"accent-picker"); self.assertNotContains(r,"فقط سفارش‌های")
        r=self.client.get(reverse("order-list")+"?q=ر&partial=1")
        self.assertNotContains(r,"مریم کریمی")

class SkillsV17Tests(TestCase):
    """v17: jalali dates, toast, timeline, roles/permissions audit."""
    def setUp(self):
        self.w=Workshop.objects.create(name="تعمیرگاه آریا")
        self.owner=User.objects.create_user("aria",password="x")
        Profile.objects.create(user=self.owner,workshop=self.w,role="owner")
        self.viewer=User.objects.create_user("watcher",password="x")
        Profile.objects.create(user=self.viewer,workshop=self.w,role="viewer")
        self.order=Order.objects.create(workshop=self.w,customer_name="علی رضایی",customer_phone="09120000001",device="Galaxy A54",issue="صفحه",status="repairing")
    def test_jalali_conversion_known_dates(self):
        from .templatetags.fa import _gregorian_to_jalali as g
        self.assertEqual(g(2024,3,20),(1403,1,1))
        self.assertEqual(g(2026,12,26),(1405,10,5))
        self.assertEqual(g(2025,3,20),(1403,12,30))  # leap Esfand
    def test_jalali_date_shown_on_card_and_detail(self):
        self.client.force_login(self.owner)
        r=self.client.get(reverse("order-list"))
        self.assertContains(r,"۱۴۰")  # Jalali year, Persian digits
        r=self.client.get(reverse("order-detail",args=[self.order.pk]))
        self.assertContains(r,"تاریخ ثبت")
    def test_status_save_shows_toast(self):
        self.client.force_login(self.owner)
        r=self.client.post(reverse("order-detail",args=[self.order.pk]),{"status":"ready"},follow=True)
        self.assertContains(r,"toast")
        self.assertContains(r,"آماده تحویل")
        self.order.refresh_from_db(); self.assertEqual(self.order.status,"ready")
    def test_timeline_marks_current_step(self):
        self.client.force_login(self.owner)
        r=self.client.get(reverse("order-detail",args=[self.order.pk]))
        self.assertContains(r,'aria-current="step"')
        self.assertContains(r,"step done")
        self.assertContains(r,"تحویل‌شده")
    def test_viewer_cannot_change_status(self):
        self.client.force_login(self.viewer)
        r=self.client.get(reverse("order-detail",args=[self.order.pk]))
        self.assertNotContains(r,"ذخیره وضعیت")
        r=self.client.post(reverse("order-detail",args=[self.order.pk]),{"status":"ready"})
        self.assertEqual(r.status_code,403)
        self.order.refresh_from_db(); self.assertEqual(self.order.status,"repairing")
    def test_user_without_workshop_gets_403_not_500(self):
        lonely=User.objects.create_user("lonely",password="x")
        self.client.force_login(lonely)
        self.assertEqual(self.client.get(reverse("order-list")).status_code,403)
    def test_superuser_gets_no_cross_workshop_access(self):
        admin=User.objects.create_superuser("root",password="x")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("order-list")).status_code,403)
    def test_spec_preserved_no_create_edit_or_color_controls(self):
        self.client.force_login(self.owner)
        r=self.client.get(reverse("order-list"))
        for banned in ["سفارش جدید","ویرایش اطلاعات","accent","محدودیت در بک‌اند"]:
            self.assertNotContains(r,banned)


class MobileFirstViewportTests(TestCase):
    def test_mobile_compaction_css_present(self):
        from django.contrib.staticfiles import finders
        css=Path(finders.find("orders/app.css")).read_text(encoding="utf-8")
        self.assertIn("v19: mobile first viewport",css)
        self.assertIn(".stats{grid-template-columns:repeat(5,1fr)",css)
