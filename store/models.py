import uuid
from decimal import Decimal
from urllib.parse import quote
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator, URLValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

class Category(models.Model):
    name = models.CharField('nume', max_length=100)
    slug = models.SlugField(unique=True)
    class Meta:
        verbose_name = 'categorie'
        verbose_name_plural = 'categorii'
    def __str__(self):
        return self.name

class Book(models.Model):
    title = models.CharField('titlu', max_length=200)
    slug = models.SlugField(unique=True)
    author = models.CharField('autor', max_length=160)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='categorie')
    description = models.TextField('descriere')
    price = models.DecimalField('preț', max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    stock = models.PositiveIntegerField('stoc', default=0)
    active = models.BooleanField('publicată', default=True)
    class Meta:
        ordering = ['title']
        verbose_name = 'carte'
        verbose_name_plural = 'cărți'
        constraints = [models.CheckConstraint(condition=models.Q(price__gt=0), name='book_positive_price')]
    def __str__(self):
        return self.title
    def get_absolute_url(self):
        return reverse('book', args=[self.slug])
    @property
    def cover_asset(self):
        covers = {'micul-print', 'o-camera-doar-a-ei', 'padurea-spanzuratilor', 'pride-and-prejudice'}
        return f'covers/{self.slug}.svg' if self.slug in covers else ''

class ArticleQuerySet(models.QuerySet):
    def public(self):
        return self.filter(published=True, publication_date__lte=timezone.localdate())


class Article(models.Model):
    class Language(models.TextChoices):
        ROMANIAN = 'ro', 'Română'
        ENGLISH = 'en', 'Engleză'
        FRENCH = 'fr', 'Franceză'

    class DatePrecision(models.TextChoices):
        DAY = 'day', 'Zi, lună și an'
        YEAR = 'year', 'Doar anul'

    class Kind(models.TextChoices):
        EDITORIAL = 'editorial', 'Articol editorial'
        ACADEMIC = 'academic', 'Articol academic'

    title = models.CharField('titlu', max_length=200)
    slug = models.SlugField(unique=True)
    kind = models.CharField('tip articol', max_length=15, choices=Kind.choices, default=Kind.EDITORIAL)
    authors = models.CharField('autori', max_length=350, blank=True)
    affiliation = models.CharField('afiliere instituțională', max_length=350, blank=True)
    subject = models.CharField('domeniu', max_length=120, blank=True)
    excerpt = models.CharField('introducere', max_length=350)
    abstract = models.TextField('rezumat', blank=True)
    keywords = models.CharField('cuvinte-cheie', max_length=350, blank=True, help_text='Separate prin virgulă.')
    body = models.TextField('conținut')
    references = models.TextField('bibliografie / referințe', blank=True)
    publication_title = models.CharField('revistă / publicație originală', max_length=250, blank=True)
    citation_details = models.CharField('volum, număr, pagini', max_length=200, blank=True)
    doi = models.CharField('DOI', max_length=255, blank=True,
                           validators=[RegexValidator(r'^10\.\d{4,9}/[^\s<>\"]+$', 'Introdu un DOI de forma 10.1234/articol, fără prefixul https://doi.org/.')])
    source_url = models.URLField('link către publicația originală', max_length=500, blank=True,
                                validators=[URLValidator(schemes=['http', 'https'])])
    publication_date = models.DateField('data publicării', default=timezone.localdate)
    published = models.BooleanField('publicat', default=False)
    language = models.CharField('limba originală', max_length=2, choices=Language.choices, default=Language.ROMANIAN)
    publication_date_precision = models.CharField('precizia datei', max_length=4, choices=DatePrecision.choices, default=DatePrecision.DAY,
        help_text='Alege doar anul dacă sursa nu precizează ziua și luna; în câmpul dată se poate introduce 1 ianuarie din acel an.')
    is_reference = models.BooleanField('fișă de publicație', default=False,
        help_text='Prezentare editorială cu link la original, fără republicarea textului integral.')
    license_name = models.CharField('licența de republicare', max_length=120, blank=True)
    license_url = models.URLField('link licență', blank=True, validators=[URLValidator(schemes=['http', 'https'])])
    created_at = models.DateTimeField(auto_now_add=True)
    objects = ArticleQuerySet.as_manager()
    class Meta:
        ordering = ['-publication_date', '-created_at']
        verbose_name = 'articol'
        verbose_name_plural = 'articole'
    def __str__(self):
        return self.title
    def get_absolute_url(self):
        return reverse('article', args=[self.slug])
    def clean(self):
        super().clean()
        errors = {}
        if self.is_reference and not self.source_url:
            errors['source_url'] = 'Adaugă linkul publicației originale pentru această fișă.'
        if bool(self.license_name) != bool(self.license_url):
            errors['license_url'] = 'Completează atât denumirea licenței, cât și linkul ei.'
        if self.kind == self.Kind.ACADEMIC:
            if not self.authors.strip():
                errors['authors'] = 'Precizează autorii articolului academic.'
            if not self.abstract.strip():
                errors['abstract'] = 'Adaugă rezumatul articolului academic.'
        if errors:
            raise ValidationError(errors)
    @property
    def doi_url(self):
        return f'https://doi.org/{quote(self.doi, safe="/")}' if self.doi else ''
    @property
    def publication_date_label(self):
        return str(self.publication_date.year) if self.publication_date_precision == self.DatePrecision.YEAR else date_format(self.publication_date, 'd F Y')
    @property
    def publication_date_iso(self):
        return str(self.publication_date.year) if self.publication_date_precision == self.DatePrecision.YEAR else self.publication_date.isoformat()
    @property
    def citation(self):
        parts = [self.authors, f'({self.publication_date.year}).', self.title + '.', self.publication_title, self.citation_details]
        if self.doi:
            parts.append(self.doi_url)
        elif self.source_url:
            parts.append(self.source_url)
        return ' '.join(part for part in parts if part)

class Order(models.Model):
    class Payment(models.TextChoices):
        COD = 'cod', 'Ramburs la curier'
        TEST = 'test', 'Plată online — simulator local'
        LEGACY = 'legacy', 'Metodă anterioară — necesită actualizare'
    class Status(models.TextChoices):
        PENDING = 'pending', 'Neachitată'
        PAID = 'paid', 'Achitată'
        TEST_PAID = 'test_paid', 'Plată de test reușită'
    class Fulfillment(models.TextChoices):
        NEW = 'new', 'Nouă'
        READY = 'ready', 'Pregătită pentru expediere'
        SHIPPED = 'shipped', 'Expediată'
        DELIVERED = 'delivered', 'Livrată'
        ARCHIVED = 'archived', 'Încheiată — versiune anterioară'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('nume', max_length=150)
    email = models.EmailField()
    phone = models.CharField('telefon', max_length=30)
    county = models.CharField('județ / București', max_length=80, blank=True)
    city = models.CharField('localitate', max_length=100, blank=True)
    address = models.CharField('adresă de livrare', max_length=250, blank=True)
    postal_code = models.CharField('cod poștal', max_length=6, blank=True,
                                   validators=[RegexValidator(r'^\d{6}$', 'Codul poștal trebuie să conțină 6 cifre.')])
    courier = models.CharField('curier', max_length=100, blank=True)
    tracking_number = models.CharField('număr AWB', max_length=100, blank=True)
    payment_method = models.CharField('metodă plată', max_length=10, choices=Payment.choices)
    payment_status = models.CharField('stare plată', max_length=15, choices=Status.choices, default=Status.PENDING)
    fulfillment_status = models.CharField('stare comandă', max_length=15, choices=Fulfillment.choices, default=Fulfillment.NEW)
    total = models.DecimalField('total', max_digits=12, decimal_places=2)
    shipping_cost = models.DecimalField('transport', max_digits=9, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(Decimal('0.00'))])
    checkout_token = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'comandă'
        verbose_name_plural = 'comenzi'
        constraints = [models.CheckConstraint(condition=models.Q(shipping_cost__gte=0) & models.Q(total__gte=models.F('shipping_cost')), name='order_valid_shipping_total')]
    def __str__(self):
        return str(self.pk)[:8]
    @property
    def subtotal(self):
        return self.total - self.shipping_cost

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    book = models.ForeignKey(Book, on_delete=models.PROTECT)
    title = models.CharField('titlu', max_length=200)
    unit_price = models.DecimalField('preț unitar', max_digits=9, decimal_places=2)
    quantity = models.PositiveIntegerField('cantitate', validators=[MinValueValidator(1)])
    class Meta:
        verbose_name = 'carte comandată'
        verbose_name_plural = 'cărți comandate'
    @property
    def subtotal(self):
        return self.unit_price * self.quantity
