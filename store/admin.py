from django.contrib import admin
from .models import Article, Book, Category, Order, OrderItem

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'price', 'stock', 'active']
    list_filter = ['category', 'active']
    search_fields = ['title', 'author']
    prepopulated_fields = {'slug': ('title',)}

@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ['title', 'published', 'created_at']
    prepopulated_fields = {'slug': ('title',)}

class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ['title', 'unit_price', 'quantity']
    readonly_fields = fields
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'total', 'payment_method', 'payment_status', 'fulfillment_status', 'created_at']
    list_filter = ['payment_method', 'payment_status', 'fulfillment_status']
    search_fields = ['name', 'email', 'phone']
    readonly_fields = ['id', 'name', 'email', 'phone', 'total', 'payment_method', 'payment_status', 'checkout_token', 'created_at']
    inlines = [ItemInline]
    actions = ['confirm_pickup_payment']
    @admin.action(description='Confirmă încasarea la ridicare')
    def confirm_pickup_payment(self, request, queryset):
        count = queryset.filter(payment_method=Order.Payment.PICKUP, payment_status=Order.Status.PENDING).update(payment_status=Order.Status.PAID)
        self.message_user(request, f'{count} plăți confirmate.')
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
