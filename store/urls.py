from django.urls import path
from . import views
urlpatterns = [
    path('', views.home, name='home'),
    path('carti/', views.catalog, name='catalog'),
    path('carti/<slug:slug>/', views.book, name='book'),
    path('articole/', views.articles, name='articles'),
    path('articole/<slug:slug>/', views.article, name='article'),
    path('cos/', views.cart, name='cart'),
    path('cos/<int:pk>/', views.cart_update, name='cart_update'),
    path('comanda/', views.checkout, name='checkout'),
    path('comenzi/<uuid:pk>/', views.order, name='order'),
    path('comenzi/<uuid:pk>/simulare/', views.simulate_payment, name='simulate_payment'),
]
