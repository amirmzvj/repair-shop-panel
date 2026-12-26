from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, redirect, render
from .forms import OrderCreateForm
from .models import Order

def own_orders(request):
    # Backend tenant isolation: every query starts from the logged-in user's workshop.
    return Order.objects.filter(workshop=request.user.profile.workshop)

_DIGITS=str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789")

def filtered_orders(request):
    """Search/status filtering, always on top of the tenant-scoped queryset.

    Live-search (partial) and full-page requests share this exact path, so
    typing/deleting in the search box can never leak another workshop's
    orders. Persian/Arabic digits are normalised so phone search works
    however the number is typed.
    """
    orders=own_orders(request)
    q=request.GET.get("q","").strip()
    status=request.GET.get("status","").strip()
    if status not in Order.Status.values:
        status=""
    if q:
        q_digits=q.translate(_DIGITS)
        orders=orders.filter(Q(customer_name__icontains=q)|Q(customer_phone__icontains=q_digits)|Q(device__icontains=q))
    if status:
        orders=orders.filter(status=status)
    return orders,q,status

@login_required
def order_list(request):
    orders,q,status=filtered_orders(request)
    # Live search: return only the cards fragment; JS swaps it in without a
    # full reload. Empty q here means "all orders" (within status filter),
    # which is what restores the list when the user deletes the search text.
    if request.GET.get("partial")=="1" or request.headers.get("X-Live-Search")=="1":
        return render(request,"orders/_order_cards.html",{"orders":orders})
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

@login_required
def order_update(request,pk):
    # Same tenant-scoped lookup as detail: editing another workshop's order
    # is a backend 404 for both GET and POST, not merely a hidden button.
    order=get_object_or_404(own_orders(request),pk=pk)
    if request.method=="POST":
        form=OrderCreateForm(request.POST,instance=order)
        if form.is_valid():
            edited=form.save(commit=False)
            # Workshop is not a form field; keep the original tenant even if
            # a forged workshop id is present in POST data.
            edited.workshop=order.workshop
            edited.save()
            return redirect("order-detail",pk=edited.pk)
    else:
        form=OrderCreateForm(instance=order)
    return render(request,"orders/order_form.html",{"form":form,"order":order,"is_edit":True})
