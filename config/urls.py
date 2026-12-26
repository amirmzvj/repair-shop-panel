from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from orders import views
urlpatterns=[
 path("admin/",admin.site.urls),
 path("",views.order_list,name="order-list"),
 path("orders/new/",views.order_create,name="order-create"),
 path("orders/<int:pk>/",views.order_detail,name="order-detail"),
 path("orders/<int:pk>/edit/",views.order_update,name="order-update"),
 path("login/",auth_views.LoginView.as_view(template_name="registration/login.html"),name="login"),
 path("logout/",auth_views.LogoutView.as_view(),name="logout"),
]
