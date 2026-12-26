import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from functools import wraps
from django.core.cache import cache

audit_log = logging.getLogger("orders.audit")
from django.db.models import Count
import re
import unicodedata
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from .models import Order

def workshop_required(view):
    """Roles/permissions audit: a signed-in user with no workshop profile
    gets a clean 403 (never a 500, never another tenant's data), and
    staff/superuser flags grant no cross-workshop access here."""
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        if not hasattr(request.user,"profile"):
            raise PermissionDenied("حساب شما به تعمیرگاهی وصل نیست.")
        return view(request,*args,**kwargs)
    return wrapped

def own_orders(request):
    # Backend tenant isolation: every query starts from the logged-in user's workshop.
    return Order.objects.select_related("workshop").filter(workshop=request.user.profile.workshop)

_DIGITS=str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789")
_FA_CHARS=str.maketrans({"ي":"ی","ى":"ی","ك":"ک","ة":"ه","ؤ":"و","إ":"ا","أ":"ا","آ":"ا","ٱ":"ا","ۀ":"ه"})

def _normalize_fa(text):
    """Normalise Persian/Arabic spelling for search comparisons.

    Arabic ي/ك, hamza forms, diacritics and tatweel should not change
    whether a name matches. ZWNJ/hyphens become token boundaries, so
    «رضا‌زاده» can be found from the start of either part.
    """
    text=(text or "").translate(_FA_CHARS).translate(_DIGITS).casefold()
    text="".join(ch for ch in text if unicodedata.category(ch)!="Mn" and ch!="ـ")
    return re.sub(r"[\u200c\u200d\-_/]+"," ",text)

def _tokens(text):
    return [t for t in re.split(r"\s+",_normalize_fa(text).strip()) if t]

def _name_matches(customer_name,query):
    """Name search is token-prefix only, never substring-in-the-middle.

    «ر» matches «رضا احمدی» and «علی رضازاده» (start of first name or
    surname) but not «مریم کریمی», where ر is only in the middle.
    Multi-word queries must line up with consecutive name tokens, and
    joined spelling («رضازاده» for «رضا زاده»/«رضا‌زاده») also works
    when it starts at a token boundary.
    """
    name_tokens=_tokens(customer_name)
    query_tokens=_tokens(query)
    if not name_tokens or not query_tokens:
        return False
    if len(query_tokens)==1:
        q=query_tokens[0]
        if any(token.startswith(q) for token in name_tokens):
            return True
        # Joined spelling from a token boundary: «رضازاده» finds
        # «علی رضا زاده»/«علی رضا‌زاده», but «ریمی» still cannot find
        # «مریم کریمی» because it starts in the middle of a token.
        joined_name="".join(name_tokens); boundary=0
        for token in name_tokens:
            if joined_name[boundary:].startswith(q):
                return True
            boundary+=len(token)
        return False
    # Consecutive tokens, each matched from its start.
    for start in range(len(name_tokens)-len(query_tokens)+1):
        if all(name_tokens[start+i].startswith(query_tokens[i]) for i in range(len(query_tokens))):
            return True
    # Joined query starting at a token boundary (رضا زاده -> رضازاده).
    joined_query="".join(query_tokens)
    boundary=0
    joined_name="".join(name_tokens)
    for token in name_tokens:
        if joined_name[boundary:].startswith(joined_query):
            return True
        boundary+=len(token)
    return False

def _order_matches(order,query):
    if _name_matches(order.customer_name,query):
        return True
    # Phone: partial-number substring is sensible (people remember the
    # last digits); Persian/Arabic digits are normalised first.
    q_digits=_normalize_fa(query).replace(" ","")
    phone=_normalize_fa(order.customer_phone).replace(" ","")
    if q_digits.isdigit() and q_digits in phone:
        return True
    # Device: token-prefix too, so «gal»/«a5» find Galaxy A54 without
    # matching letters buried inside a model name.
    device_tokens=_tokens(order.device)
    query_tokens=_tokens(query)
    return bool(query_tokens) and all(
        any(token.startswith(q) for token in device_tokens) for q in query_tokens
    )

def filtered_orders(request):
    """Search/status filtering, always on top of the tenant-scoped queryset.

    Live-search (partial) and full-page requests share this exact path, so
    typing/deleting in the search box can never leak another workshop's
    orders. Name search matches only the start of the first name or
    surname (token prefix), never letters in the middle of a name.
    Persian/Arabic digits are normalised so phone search works however
    the number is typed.
    """
    orders=own_orders(request)
    q=request.GET.get("q","").strip()
    status=request.GET.get("status","").strip()
    if status not in Order.Status.values:
        status=""
    if status:
        orders=orders.filter(status=status)
    if q:
        # Filter in Python on the tenant-scoped queryset: SQLite icontains
        # cannot express Persian token-prefix matching («ر» must not match
        # «مریم کریمی»). The queryset is already limited to this workshop.
        orders=[order for order in orders if _order_matches(order,q)]
    return orders,q,status

@login_required
@workshop_required
def order_list(request):
    orders,q,status=filtered_orders(request)
    # Live search: return only the cards fragment; JS swaps it in without a
    # full reload. Empty q here means "all orders" (within status filter),
    # which is what restores the list when the user deletes the search text.
    if request.GET.get("partial")=="1" or request.headers.get("X-Live-Search")=="1":
        return render(request,"orders/_order_cards.html",{"orders":orders})
    # Per-workshop cached aggregate (privacy-safe local analytics: counts only,
    # no third-party tracker). Invalidated whenever a status changes.
    cache_key=f"order-counts:{request.user.profile.workshop_id}"
    counts=cache.get(cache_key)
    if counts is None:
        counts={row["status"]:row["n"] for row in own_orders(request).values("status").annotate(n=Count("id"))}
        cache.set(cache_key,counts,60)
    return render(request,"orders/order_list.html",{"orders":orders,"q":q,"status":status,"statuses":Order.Status.choices,"counts":counts,"total":sum(counts.values()),"ready":counts.get("ready",0),"active":sum(counts.get(k,0) for k in ("received","repairing","ready")),"pipeline_total":max(sum(counts.values()),1)})

@login_required
@workshop_required
def order_detail(request,pk):
    # get_object_or_404 on the tenant-scoped queryset -> another workshop's
    # order is 404 for viewing AND status change, not just hidden in UI.
    order=get_object_or_404(own_orders(request),pk=pk)
    error=""
    if request.method=="POST":
        if request.user.profile.role=="viewer":
            raise PermissionDenied("نقش شما فقط مشاهده است و نمی‌تواند وضعیت را عوض کند.")
        # Per employer spec this page only changes status; any other posted
        # fields (name, phone, cost, workshop...) are ignored entirely.
        status=request.POST.get("status","").strip()
        if status in Order.Status.values:
            old_status=order.status
            order.status=status
            order.save(update_fields=["status","updated_at"])
            cache.delete(f"order-counts:{order.workshop_id}")
            # Audit trail: ids + transition only, never customer name/phone.
            audit_log.info("status_change workshop=%s order=%s user=%s %s->%s",
                           order.workshop_id,order.pk,request.user.pk,old_status,status)
            messages.success(request,f"وضعیت سفارش #{str(order.pk).translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))} به «{order.get_status_display()}» تغییر کرد.")
            return redirect("order-detail",pk=order.pk)
        error="وضعیت معتبر انتخاب کنید."
    values=Order.Status.values; current=values.index(order.status)
    steps=[{"value":val,"label":label,"state":"done" if i<current else "current" if i==current else "todo","pos":i+1} for i,(val,label) in enumerate(Order.Status.choices)]
    return render(request,"orders/order_detail.html",{"order":order,"statuses":Order.Status.choices,"error":error,"steps":steps,"step_pos":current+1,"can_change":request.user.profile.role!="viewer"})


def healthz(request):
    return JsonResponse({"status":"ok"})
