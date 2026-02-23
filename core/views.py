from decimal import Decimal
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

from .decorators import admin_required
from .forms import ProductForm, CustomerForm
from .models import (
    Category, Product, Customer,
    Bill, BillItem,
    Supplier, StockEntry,
    ActivityLog
)


# ---------------------------
# AUTH
# ---------------------------
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect(request.GET.get("next") or "dashboard")

        return render(request, "login.html", {"error": "Invalid credentials"})

    return render(request, "login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


# ---------------------------
# DASHBOARD
# ---------------------------
@login_required
def dashboard(request):
    products_count = Product.objects.count()
    customers_count = Customer.objects.count()

    today = timezone.localdate()
    bills_today = Bill.objects.filter(created_at__date=today)
    bills_today_count = bills_today.count()
    sales_today = bills_today.aggregate(s=Sum("total_amount"))["s"] or Decimal("0")

    # last 7 days sales
    labels = []
    values = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        total = Bill.objects.filter(created_at__date=d).aggregate(s=Sum("total_amount"))["s"] or Decimal("0")
        labels.append(d.strftime("%d %b"))
        values.append(float(total))

    # low stock
    low_stock = Product.objects.filter(stock_qty__lte=F("low_stock_threshold")).order_by("stock_qty")[:10]

    # mini “prediction”: average last 7 days
    prediction = Decimal(str(sum(values) / 7.0)) if values else Decimal("0")

    ctx = {
        "stats": {
            "products": products_count,
            "customers": customers_count,
            "bills_today": bills_today_count,
            "sales_today": sales_today,
        },
        "chart_labels": labels,
        "chart_values": values,
        "low_stock": low_stock,
        "prediction": round(prediction, 2),
    }
    return render(request, "dashboard.html", ctx)


# ---------------------------
# PRODUCTS
# ---------------------------
@login_required
def product_list(request):
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("cat", "").strip()

    qs = Product.objects.select_related("category").all().order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)
    if cat:
        qs = qs.filter(category_id=cat)

    return render(request, "products/list.html", {
        "products": qs,
        "categories": Category.objects.all().order_by("name")
    })


@login_required
@admin_required
def product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            p = form.save()
            ActivityLog.objects.create(user=request.user, action=f"Created product: {p.name}")
            return redirect("product_list")
    else:
        form = ProductForm()

    return render(request, "products/form.html", {"form": form, "title": "Add Product"})


@login_required
@admin_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            p = form.save()
            ActivityLog.objects.create(user=request.user, action=f"Updated product: {p.name}")
            return redirect("product_list")
    else:
        form = ProductForm(instance=product)

    return render(request, "products/form.html", {"form": form, "title": "Edit Product"})


@login_required
@admin_required
def product_delete(request, pk):
    obj = get_object_or_404(Product, pk=pk)

    if request.method == "POST":
        name = obj.name
        obj.delete()
        ActivityLog.objects.create(user=request.user, action=f"Deleted product: {name}")
        return redirect("product_list")

    return render(request, "confirm_delete.html", {"obj": obj, "back_url": "product_list"})


# ---------------------------
# CUSTOMERS
# ---------------------------
@login_required
def customer_list(request):
    q = request.GET.get("q", "").strip()
    qs = Customer.objects.all().order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)

    return render(request, "customers/list.html", {"customers": qs})


@login_required
@admin_required
def customer_create(request):
    if request.method == "POST":
        form = CustomerForm(request.POST)
        if form.is_valid():
            c = form.save()
            ActivityLog.objects.create(user=request.user, action=f"Created customer: {c.name}")
            return redirect("customer_list")
    else:
        form = CustomerForm()

    return render(request, "customers/form.html", {"form": form, "title": "Add Customer"})


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    bills = Bill.objects.filter(customer=customer).order_by("-created_at")[:20]
    return render(request, "customers/detail.html", {"customer": customer, "bills": bills})


# ---------------------------
# BILLING
# ---------------------------
@login_required
def bill_create(request):
    customers = Customer.objects.all().order_by("name")
    products = Product.objects.select_related("category").all().order_by("name")
    categories = Category.objects.all().order_by("name")

    if request.method == "POST":
        customer_id = request.POST.get("customer") or None

        # IMPORTANT: multiple items will come as repeated fields
        product_ids = request.POST.getlist("product_id")
        qtys = request.POST.getlist("qty")

        discount = Decimal(request.POST.get("discount_amount") or "0")
        gst_percent = Decimal(request.POST.get("gst_percent") or "0")
        payment_mode = request.POST.get("payment_mode") or "CASH"

        if not product_ids:
            return render(request, "billing/new.html", {
                "customers": customers,
                "products": products,
                "categories": categories,
                "error": "Add at least one item."
            })

        bill = Bill.objects.create(
            customer_id=customer_id,
            created_by=request.user,
            discount_amount=discount,
            gst_percent=gst_percent,
            payment_mode=payment_mode,
        )

        subtotal = Decimal("0")

        for pid, q in zip(product_ids, qtys):
            if not pid:
                continue
            qty = int(q or 1)
            product = get_object_or_404(Product, pk=int(pid))

            if product.stock_qty < qty:
                bill.delete()
                return render(request, "billing/new.html", {
                    "customers": customers,
                    "products": products,
                    "categories": categories,
                    "error": f"Not enough stock for {product.name}. Available: {product.stock_qty}"
                })

            price = Decimal(str(product.price))
            line_total = price * qty
            subtotal += line_total

            BillItem.objects.create(
                bill=bill,
                product=product,
                qty=qty,
                price_at_sale=price,
                line_total=line_total
            )

            # reduce stock
            product.stock_qty -= qty
            product.save()

        # apply discount + gst
        after_discount = max(subtotal - discount, Decimal("0"))
        gst_amount = (after_discount * gst_percent) / Decimal("100")
        total = after_discount + gst_amount

        bill.subtotal = subtotal
        bill.gst_amount = gst_amount
        bill.total_amount = total
        bill.save()

        ActivityLog.objects.create(user=request.user, action=f"Created bill #{bill.id} total ₹{bill.total_amount}")

        return redirect("bill_detail", pk=bill.id)

    return render(request, "billing/new.html", {
        "customers": customers,
        "products": products,
        "categories": categories,
    })


@login_required
def bill_detail(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    return render(request, "billing/detail.html", {"bill": bill})


@login_required
def bill_list(request):
    q = request.GET.get("q", "").strip()
    date = request.GET.get("date", "").strip()

    qs = Bill.objects.select_related("customer").all().order_by("-created_at")
    if q:
        qs = qs.filter(customer__name__icontains=q)
    if date:
        qs = qs.filter(created_at__date=date)

    return render(request, "billing/list.html", {"bills": qs})


@login_required
def bill_pdf(request, pk):
    bill = get_object_or_404(Bill, pk=pk)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="bill_{bill.id}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4
    y = height - 50

    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, y, f"Storify Invoice - Bill #{bill.id}")
    y -= 25

    p.setFont("Helvetica", 11)
    p.drawString(50, y, f"Date: {bill.created_at.strftime('%d-%m-%Y %H:%M')}")
    y -= 18
    p.drawString(50, y, f"Customer: {bill.customer.name if bill.customer else 'Walk-in'}")
    y -= 18
    p.drawString(50, y, f"Payment Mode: {bill.payment_mode}")
    y -= 25

    p.setFont("Helvetica-Bold", 11)
    p.drawString(50, y, "Items")
    y -= 15

    p.setFont("Helvetica", 10)
    for item in bill.items.all():
        p.drawString(50, y, f"{item.product.name}  x{item.qty}  @₹{item.price_at_sale}  = ₹{item.line_total}")
        y -= 14
        if y < 80:
            p.showPage()
            y = height - 50

    y -= 10
    p.setFont("Helvetica-Bold", 11)
    p.drawString(50, y, f"Subtotal: ₹{bill.subtotal}")
    y -= 16
    p.drawString(50, y, f"Discount: ₹{bill.discount_amount}")
    y -= 16
    p.drawString(50, y, f"GST ({bill.gst_percent}%): ₹{bill.gst_amount}")
    y -= 16
    p.drawString(50, y, f"Total: ₹{bill.total_amount}")

    p.showPage()
    p.save()
    return response


@login_required
def sales_csv(request):
    # simple CSV export
    rows = Bill.objects.select_related("customer").order_by("-created_at")[:500]

    out = ["id,date,customer,total,payment_mode"]
    for b in rows:
        cust = b.customer.name if b.customer else "Walk-in"
        out.append(f"{b.id},{b.created_at.date()},{cust},{b.total_amount},{b.payment_mode}")

    resp = HttpResponse("\n".join(out), content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="sales.csv"'
    return resp


# ---------------------------
# STOCK
# ---------------------------
@login_required
@admin_required
def stock_add(request):
    products = Product.objects.all().order_by("name")
    suppliers = Supplier.objects.all().order_by("name")

    if request.method == "POST":
        product_id = request.POST.get("product")
        supplier_id = request.POST.get("supplier") or None
        qty_added = int(request.POST.get("qty_added") or 0)
        cost_price = Decimal(request.POST.get("cost_price") or "0")

        product = get_object_or_404(Product, pk=product_id)
        product.stock_qty += qty_added
        product.save()

        StockEntry.objects.create(
            product=product,
            supplier_id=supplier_id,
            qty_added=qty_added,
            cost_price=cost_price,
            created_by=request.user
        )

        ActivityLog.objects.create(user=request.user, action=f"Added stock {qty_added} to {product.name}")
        return redirect("product_list")

    return render(request, "stock/new.html", {"products": products, "suppliers": suppliers})


# ---------------------------
# ANALYTICS
# ---------------------------
@login_required
def top_products(request):
    data = (BillItem.objects
            .values("product__name")
            .annotate(total_qty=Sum("qty"))
            .order_by("-total_qty")[:20])

    return render(request, "analytics/top_products.html", {"data": data})


# ---------------------------
# LOGS (admin only)
# ---------------------------
@login_required
@admin_required
def activity_logs(request):
    logs = ActivityLog.objects.select_related("user").order_by("-created_at")[:200]
    return render(request, "logs/list.html", {"logs": logs})


@login_required
@admin_required
def category_list(request):
    cats = Category.objects.all().order_by("name")
    return render(request, "categories/list.html", {"categories": cats})


@login_required
@admin_required
def category_create(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if name:
            Category.objects.get_or_create(name=name)
            messages.success(request, "Category added.")
            return redirect("category_list")
        messages.error(request, "Category name required.")
    return render(request, "categories/new.html")


@login_required
@admin_required
def category_delete(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        cat.delete()
        messages.success(request, "Category deleted.")
        return redirect("category_list")
    return render(request, "confirm_delete.html", {"obj": cat, "back_url": "category_list"})