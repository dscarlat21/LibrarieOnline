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
    list_display = ['title', 'kind', 'authors', 'subject', 'publication_date', 'published']
    list_filter = ['kind', 'published', 'subject', 'language', 'is_reference']
    search_fields = ['title', 'authors', 'keywords', 'doi', 'abstract']
    date_hierarchy = 'publication_date'
    prepopulated_fields = {'slug': ('title',)}
    fieldsets = [
        ('Publicare', {'fields': ['title', 'slug', 'kind', 'authors', 'affiliation', 'subject', 'language', 'publication_date', 'publication_date_precision', 'published']}),
        ('Textul articolului', {'fields': ['excerpt', 'abstract', 'keywords', 'body']}),
        ('Referințe și sursa originală', {'fields': ['is_reference', 'references', 'publication_title', 'citation_details', 'doi', 'source_url', 'license_name', 'license_url']}),
    ]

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
    readonly_fields = ['id', 'name', 'email', 'phone', 'county', 'city', 'address', 'postal_code', 'subtotal', 'shipping_cost', 'total', 'payment_method', 'payment_status', 'checkout_token', 'created_at']
    fieldsets = [
        ('Comandă', {'fields': ['id', 'created_at', 'fulfillment_status']}),
        ('Client și adresă de livrare', {'fields': ['name', 'email', 'phone', 'county', 'city', 'address', 'postal_code']}),
        ('Plată', {'fields': ['payment_method', 'payment_status', 'subtotal', 'shipping_cost', 'total']}),
        ('Expediere', {'fields': ['courier', 'tracking_number']}),
        ('Identificator checkout', {'fields': ['checkout_token'], 'classes': ['collapse']}),
    ]
    inlines = [ItemInline]
    actions = ['confirm_cod_payment']
    @admin.action(description='Confirmă rambursul încasat pentru comenzile livrate', permissions=['change'])
    def confirm_cod_payment(self, request, queryset):
        count = queryset.filter(payment_method=Order.Payment.COD, payment_status=Order.Status.PENDING, fulfillment_status=Order.Fulfillment.DELIVERED).update(payment_status=Order.Status.PAID)
        self.message_user(request, f'{count} plăți ramburs confirmate. Sunt eligibile numai comenzile livrate.')
    @admin.display(description='Subtotal cărți')
    def subtotal(self, obj):
        return obj.subtotal
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
