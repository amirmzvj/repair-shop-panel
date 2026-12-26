from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from orders.models import Workshop,Profile,Order
class Command(BaseCommand):
    help="Seed demo workshops, users and orders"
    def handle(self,*args,**opts):
        data=[
         ("تعمیرگاه آریا","aria",[("علی رضایی","09123456789","Samsung Galaxy A54","شکستگی صفحه‌نمایش","repairing",1800000),("مریم کریمی","09351234567","iPhone 13","تعویض باتری","ready",2400000),("رضا احمدی","09149876543","Xiaomi Redmi Note 12","خرابی سوکت شارژ","received",650000),("زهرا موسوی","09012345678","Samsung Galaxy S23","آب‌خوردگی و بررسی برد","repairing",3200000),("حسین نجفی","09127654321","iPhone 11","تعویض اسپیکر","delivered",900000)]),
         ("تعمیرگاه پارس","pars",[("سارا محمدی","09121112233","iPhone 14","شکستگی دوربین","received",4100000),("امید صادقی","09359876543","Poco X5","مشکل آنتن","ready",750000)]),
        ]
        for wname,username,orders in data:
            w,_=Workshop.objects.get_or_create(name=wname)
            u,_=User.objects.get_or_create(username=username)
            u.set_password("demo12345"); u.save()
            Profile.objects.get_or_create(user=u,workshop=w,defaults={"role":"owner"})
            for name,phone,device,issue,status,cost in orders:
                Order.objects.get_or_create(workshop=w,customer_phone=phone,defaults=dict(customer_name=name,device=device,issue=issue,status=status,estimated_cost=cost))
        self.stdout.write(self.style.SUCCESS("Demo data ready: aria/demo12345 and pars/demo12345"))
