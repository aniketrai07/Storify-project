from django.contrib import admin
from .models import Category, Product, Customer, Bill, BillItem, Supplier, StockEntry, ActivityLog

admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Customer)
admin.site.register(Bill)
admin.site.register(BillItem)
admin.site.register(Supplier)
admin.site.register(StockEntry)
admin.site.register(ActivityLog)