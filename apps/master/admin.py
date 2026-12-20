from django.contrib import admin

from .models import Category, Customer, Product, Supplier, Warehouse

for model in (Category, Product, Customer, Supplier, Warehouse):
    admin.site.register(model)
