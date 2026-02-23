from django import forms
from .models import Product, Customer

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "name", "category",
            "sku", "barcode", "image",
            "price", "stock_qty", "low_stock_threshold"
        ]

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ["name", "phone", "email"]