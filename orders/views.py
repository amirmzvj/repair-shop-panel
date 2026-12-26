from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, redirect, render
from .forms import OrderCreateForm
from .models import Order

def own_orders(request):
    # Backend tenant isolation: every query starts from the logged-in user's workshop.
    return Order.objects.filter(workshop=request.user.profile.workshop)

@login_required
def order_list(request):
    orders=own_orders(request)
    q=request.GET.get("q","").strip()
    status=request.GET.get("status","").strip()
    if q:
        orders=orders.filter(Q(customer_name__icontains=q)|Q(customer_phone__icontains=q)|Q(device__icontains=q))
    if status in Order.Status.values:
        orders=orders.filter(status=status)
    counts={row["status"]:row["n"] for row in own_orders(request).values("status").annotate(n=Count("id"))}
    return render(request,"orders/order_list.html",{"orders":orders,"q":q,"status":status,"statuses":Order.Status.choices,"counts":counts,"total":sum(counts.values())})

@login_required
def order_create(request):
    if request.method=="POST":
        form=OrderCreateForm(request.POST)
        if form.is_valid():
            order=form.save(commit=False)
            # Backend tenant assignment: never trust a workshop id from POST.
            order.workshop=request.user.profile.workshop
            order.save()
            return redirect("order-detail",pk=order.pk)
    else:
        form=OrderCreateForm(initial={"status":Order.Status.RECEIVED,"estimated_cost":0})
    return render(request,"orders/order_form.html",{"form":form})

@login_required
def order_detail(request,pk):
    # get_object_or_404 on the tenant-scoped queryset -> another workshop's order is 404, not just hidden in UI.
    order=get_object_or_404(own_orders(request),pk=pk)
    if request.method=="POST":
        new=request.POST.get("status")
        if new in Order.Status.values:
            order.status=new
            order.save(update_fields=["status","updated_at"])
            return redirect("order-detail",pk=order.pk)
    return render(request,"orders/order_detail.html",{"order":order,"statuses":Order.Status.choices})
