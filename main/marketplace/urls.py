from django.urls import path
from . import views

urlpatterns = [
    path('exchange/', views.exchange_home, name='exchange_home'),
    path('exchange/listings/', views.listing_list, name='listing_list'),
    path('exchange/listings/new/', views.listing_create, name='listing_create'),
    path('exchange/listings/<int:pk>/', views.listing_detail, name='listing_detail'),
    path('exchange/listings/<int:pk>/close/', views.listing_close, name='listing_close'),
    path('exchange/listings/<int:pk>/offer/', views.offer_create, name='offer_create'),
    path('exchange/offers/', views.my_offers, name='my_offers'),
    path('exchange/offers/<int:pk>/respond/', views.offer_respond, name='offer_respond'),
    path('exchange/received/', views.received_offers, name='received_offers'),
]
