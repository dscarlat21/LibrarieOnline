import uuid
from decimal import Decimal
from urllib.parse import unquote
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import CheckoutForm
from .models import Article, Book, Category, Order, OrderItem

def cart_rows(request):
    cart = request.session.get('cart', {})
    if not cart:
        return []
    books = list(Book.objects.filter(pk__in=cart))
    existing_keys = {str(book.pk) for book in books}
    if existing_keys != set(cart):
        cart = {key: value for key, value in cart.items() if key in existing_keys}
        request.session['cart'] = cart
        messages.warning(request, 'Cărțile care nu mai există în catalog au fost eliminate din coș. Verifică selecția înainte de a continua.')
    return [{'book': b, 'quantity': cart[str(b.pk)], 'subtotal': b.price * cart[str(b.pk)], 'max_quantity': min(b.stock, 99) if b.active else 0} for b in books]

def home(request):
    return render(request, 'store/home.html', {'books': Book.objects.filter(active=True).select_related('category')[:4], 'articles': Article.objects.public()[:3]})

def catalog(request):
    books = Book.objects.filter(active=True).select_related('category')
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '')
    if query:
        books = books.filter(Q(title__icontains=query) | Q(author__icontains=query))
    if category:
        books = books.filter(category__slug=category)
    sort = request.GET.get('sort', 'title')
    books = books.order_by(sort if sort in ['title', 'price', '-price'] else 'title')
    return render(request, 'store/catalog.html', {'books': books, 'categories': Category.objects.all(), 'query': query, 'selected_category': category, 'sort': sort})

def book(request, slug):
    return render(request, 'store/book.html', {'book': get_object_or_404(Book, slug=slug, active=True)})

def articles(request):
    publications = Article.objects.public()
    query = request.GET.get('q', '').strip()
    kind = request.GET.get('kind', '')
    subject = request.GET.get('subject', '')
    subjects = Article.objects.public().exclude(subject='').order_by('subject').values_list('subject', flat=True).distinct()
    if query:
        matches = (Q(title__icontains=query) | Q(authors__icontains=query) | Q(excerpt__icontains=query)
                   | Q(abstract__icontains=query) | Q(keywords__icontains=query) | Q(subject__icontains=query))
        doi_query = unquote(query[len('https://doi.org/'):]) if query.lower().startswith('https://doi.org/') else query
        if doi_query:
            matches |= Q(doi__icontains=doi_query)
        publications = publications.filter(matches)
    if kind in Article.Kind.values:
        publications = publications.filter(kind=kind)
    if subject:
        publications = publications.filter(subject=subject)
    page = Paginator(publications, 9).get_page(request.GET.get('page'))
    return render(request, 'store/articles.html', {'articles': page, 'page_obj': page, 'query': query, 'selected_kind': kind, 'selected_subject': subject, 'subjects': subjects, 'kinds': Article.Kind.choices})

def article(request, slug):
    return render(request, 'store/article.html', {'article': get_object_or_404(Article.objects.public(), slug=slug)})

@require_POST
def cart_update(request, pk):
    destination = 'cart'
    next_url = request.POST.get('next', '')
    if request.POST.get('action') == 'add' and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        destination = next_url
    cart = request.session.get('cart', {})
    book = Book.objects.filter(pk=pk).first()
    if book is None:
        cart.pop(str(pk), None)
        request.session['cart'] = cart
        messages.warning(request, 'Cartea nu mai există în catalog și a fost eliminată din coș.')
        return redirect(destination)
    try:
        quantity = int(request.POST.get('quantity', '1'))
    except (ValueError, TypeError):
        messages.error(request, 'Cantitate invalidă.')
        return redirect(destination)
    if request.POST.get('action') == 'add':
        if quantity <= 0:
            messages.error(request, 'Cantitatea adăugată trebuie să fie pozitivă.')
            return redirect(destination)
        quantity += cart.get(str(pk), 0)
    if quantity != 0 and not book.active:
        messages.error(request, 'Cartea nu mai este disponibilă. O poți elimina din coș.')
    elif quantity < 0 or quantity > min(book.stock, 99):
        messages.error(request, 'Cantitatea depășește stocul disponibil sau limita de 99 exemplare.')
    elif quantity == 0:
        cart.pop(str(pk), None)
    else:
        cart[str(pk)] = quantity
        messages.success(request, 'Cartea a fost adăugată în coș.' if request.POST.get('action') == 'add' else 'Coșul a fost actualizat.')
    request.session['cart'] = cart
    if cart and Order.objects.filter(checkout_token=request.session.get('checkout_token')).exists():
        request.session['checkout_token'] = str(uuid.uuid4())
    return redirect(destination)

def cart(request):
    rows = cart_rows(request)
    return render(request, 'store/cart.html', cart_totals(rows))


def cart_totals(rows):
    subtotal = sum((r['subtotal'] for r in rows), Decimal('0.00'))
    shipping_cost = settings.SHIPPING_FEE_RON if rows else Decimal('0.00')
    return {'rows': rows, 'item_count': sum(r['quantity'] for r in rows), 'subtotal': subtotal, 'shipping_cost': shipping_cost, 'total': subtotal + shipping_cost}

def checkout(request):
    rows = cart_rows(request)
    token = request.session.get('checkout_token')
    if not token:
        token = str(uuid.uuid4())
        request.session['checkout_token'] = token
    form = CheckoutForm(request.POST or None, initial={'checkout_token': token})
    if request.method == 'POST' and form.is_valid():
        if str(form.cleaned_data['checkout_token']) != token:
            form.add_error(None, 'Formular expirat. Reîncarcă pagina.')
        else:
            try:
                with transaction.atomic():
                    # Serializează cererile duble ale aceluiași checkout și modificările stocului.
                    from django.contrib.sessions.models import Session
                    Session.objects.select_for_update().get(session_key=request.session.session_key)
                    existing = Order.objects.filter(checkout_token=token).first()
                    if existing:
                        return redirect('order', pk=existing.pk)
                    cart_data = request.session.get('cart', {})
                    locked = list(Book.objects.select_for_update().filter(pk__in=cart_data).order_by('pk'))
                    if not cart_data or len(locked) != len(cart_data):
                        raise ValueError('Coșul este gol sau conține cărți indisponibile.')
                    total = Decimal('0')
                    for b in locked:
                        quantity = cart_data[str(b.pk)]
                        if not b.active or quantity < 1 or quantity > min(b.stock, 99):
                            raise ValueError(f'Stoc insuficient pentru „{b.title}”. Actualizează coșul.')
                        total += b.price * quantity
                    order = Order.objects.create(
                        name=form.cleaned_data['name'], email=form.cleaned_data['email'], phone=form.cleaned_data['phone'],
                        county=form.cleaned_data['county'], city=form.cleaned_data['city'], address=form.cleaned_data['address'],
                        postal_code=form.cleaned_data['postal_code'], payment_method=form.cleaned_data['payment_method'],
                        checkout_token=token, shipping_cost=settings.SHIPPING_FEE_RON, total=total + settings.SHIPPING_FEE_RON)
                    for b in locked:
                        quantity = cart_data[str(b.pk)]
                        OrderItem.objects.create(order=order, book=b, title=b.title, unit_price=b.price, quantity=quantity)
                        b.stock -= quantity
                        b.save(update_fields=['stock'])
                owned = request.session.get('orders', [])
                owned.append(str(order.pk))
                request.session['orders'] = owned
                request.session['cart'] = {}
                # Tokenul este păstrat pentru a recunoaște retrimiterile formularului.
                return redirect('order', pk=order.pk)
            except ValueError as exc:
                form.add_error(None, str(exc))
    return render(request, 'store/checkout.html', {'form': form, **cart_totals(rows)})

def owned_order(request, pk):
    if str(pk) not in request.session.get('orders', []):
        raise Http404
    return get_object_or_404(Order.objects.prefetch_related('items__book'), pk=pk)

def order(request, pk):
    obj = owned_order(request, pk)
    return render(request, 'store/order.html', {'order': obj, 'simulator': settings.PAYMENT_SIMULATOR_ENABLED})

@require_POST
def simulate_payment(request, pk):
    obj = owned_order(request, pk)
    if not settings.PAYMENT_SIMULATOR_ENABLED or obj.payment_method != Order.Payment.TEST:
        raise Http404
    result = request.POST.get('result')
    if result not in ('success', 'failure'):
        messages.error(request, 'Rezultat de simulare invalid.')
        return redirect('order', pk=pk)
    with transaction.atomic():
        obj = Order.objects.select_for_update().get(pk=pk)
        if obj.payment_status != Order.Status.PENDING:
            messages.info(request, 'Plata nu mai este în așteptare.')
        elif result == 'success':
            obj.payment_status = Order.Status.TEST_PAID
            obj.save(update_fields=['payment_status'])
            messages.success(request, 'Simulare reușită. Nu s-au încasat bani.')
        else:
            messages.error(request, 'Plata de test a fost refuzată. Poți încerca din nou.')
    return redirect('order', pk=obj.pk)
