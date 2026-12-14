import uuid
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse

class Category(models.Model):
    name = models.CharField('nume', max_length=100)
    slug = models.SlugField(unique=True)
    class Meta:
        verbose_name_plural = 'categorii'
    def __str__(self):
        return self.name

class Book(models.Model):
    title = models.CharField('titlu', max_length=200)
    slug = models.SlugField(unique=True)
    author = models.CharField('autor', max_length=160)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    description = models.TextField('descriere')
    price = models.DecimalField('preț', max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    stock = models.PositiveIntegerField('stoc', default=0)
    active = models.BooleanField('publicată', default=True)
    class Meta:
        ordering = ['title']
        constraints = [models.CheckConstraint(condition=models.Q(price__gt=0), name='book_positive_price')]
    def __str__(self):
        return self.title
    def get_absolute_url(self):
        return reverse('book', args=[self.slug])

class Article(models.Model):
    title = models.CharField('titlu', max_length=200)
    slug = models.SlugField(unique=True)
    excerpt = models.CharField('introducere', max_length=350)
    body = models.TextField('conținut')
    published = models.BooleanField('publicat', default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    def __str__(self):
        return self.title
    def get_absolute_url(self):
        return reverse('article', args=[self.slug])

class Order(models.Model):
    class Payment(models.TextChoices):
        PICKUP = 'pickup', 'Plată la ridicare'
        TEST = 'test', 'Plată online — simulator local'
    class Status(models.TextChoices):
        PENDING = 'pending', 'Neachitată'
        PAID = 'paid', 'Achitată la ridicare'
        TEST_PAID = 'test_paid', 'Plată de test reușită'
    class Fulfillment(models.TextChoices):
        NEW = 'new', 'Nouă'
        READY = 'ready', 'Pregătită pentru ridicare'
        COLLECTED = 'collected', 'Ridicată'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('nume', max_length=150)
    email = models.EmailField()
    phone = models.CharField('telefon', max_length=30)
    payment_method = models.CharField('metodă plată', max_length=10, choices=Payment.choices)
    payment_status = models.CharField('stare plată', max_length=15, choices=Status.choices, default=Status.PENDING)
    fulfillment_status = models.CharField('stare comandă', max_length=15, choices=Fulfillment.choices, default=Fulfillment.NEW)
    total = models.DecimalField('total', max_digits=12, decimal_places=2)
    checkout_token = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    def __str__(self):
        return str(self.pk)[:8]

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    book = models.ForeignKey(Book, on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    @property
    def subtotal(self):
        return self.unit_price * self.quantity
