from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from .forms import OrderCreateForm
from .models import Order

def own_orders(request):
    # Backend tenant isolation: every query starts from the logged-in user's workshop.
    return Order.objects.select_related("workshop").filter(workshop=request.user.profile.workshop)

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
    return render(request,"orders/order_list.html",{"orders":orders,"q":q,"status":status,"statuses":Order.Status.choices,"counts":counts,"total":sum(counts.values()),"ready":counts.get("ready",0),"active":sum(counts.get(k,0) for k in ("received","repairing","ready")),"pipeline_total":max(sum(counts.values()),1)})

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
    # get_object_or_404 on the tenant-scoped queryset -> another workshop's
    # order is 404 for viewing AND status change, not just hidden in UI.
    order=get_object_or_404(own_orders(request),pk=pk)
    error=""
    if request.method=="POST":
        # Per employer spec this page only changes status; any other posted
        # fields (name, phone, cost, workshop...) are ignored entirely.
        status=request.POST.get("status","").strip()
        if status in Order.Status.values:
            order.status=status
            order.save(update_fields=["status","updated_at"])
            return redirect("order-detail",pk=order.pk)
        error="وضعیت معتبر انتخاب کنید."
    return render(request,"orders/order_detail.html",{"order":order,"statuses":Order.Status.choices,"error":error})


def healthz(request):
    return JsonResponse({"status":"ok"})
