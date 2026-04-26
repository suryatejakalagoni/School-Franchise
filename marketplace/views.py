from datetime import datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

# from .models import FranchiseListing, FranchiseOffer  # moved to authentication.models — Phase 3
from authentication.models import FranchiseListing, FranchiseOffer, Campus
from authentication.utils import require_roles, get_user_campuses


@login_required
def exchange_home(request):
    profile = request.user.profile

    active_listings = FranchiseListing.objects.filter(
        status='OPEN'
    ).select_related('seller__user')

    my_listings = FranchiseListing.objects.filter(seller=profile)
    offers_sent = FranchiseOffer.objects.filter(
        buyer=profile, status='PENDING'
    ).count()
    offers_received = FranchiseOffer.objects.filter(
        listing__seller=profile, status='PENDING'
    ).count()

    return render(request, 'exchange/home.html', {
        'active_listings': active_listings[:6],
        'active_count': active_listings.count(),
        'my_listings_count': my_listings.count(),
        'offers_sent': offers_sent,
        'offers_received': offers_received,
    })


@login_required
def listing_list(request):
    profile = request.user.profile
    listings = FranchiseListing.objects.filter(
        status='OPEN'
    ).exclude(seller=profile).select_related('seller__user')

    listing_type = request.GET.get('type', '')
    if listing_type in ('FOR_SALE', 'SEEKING_ACQUISITION'):
        listings = listings.filter(listing_type=listing_type)

    return render(request, 'exchange/listing_list.html', {
        'listings': listings,
        'filter_type': listing_type,
    })


@login_required
@require_roles('OWNER', 'SUPERADMIN')
def listing_create(request):
    profile = request.user.profile
    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        campuses = Campus.objects.all()
    else:
        campuses = Campus.objects.filter(owner=profile)

    if request.method == 'POST':
        years_operating = int(request.POST.get('years_operating', 0))
        founded_year = datetime.now().year - years_operating

        listing = FranchiseListing.objects.create(
            seller=request.user.profile,
            listing_type='FOR_SALE',
            title=request.POST.get('title'),
            network_name=request.POST.get('network_name'),
            segment=request.POST.get('segment'),
            branch_count=int(request.POST.get('branch_count', 0)),
            total_students=int(request.POST.get('total_students', 0)),
            total_staff=int(request.POST.get('total_staff', 0)),
            geography=request.POST.get('geography'),
            asking_price_inr=request.POST.get('asking_price_inr'),
            annual_revenue_inr=request.POST.get('annual_revenue_inr'),
            founded_year=founded_year,
            description=request.POST.get('description'),
            highlights=request.POST.get('highlights', ''),
        )

        campus_ids = request.POST.getlist('campuses_included')
        if campus_ids:
            listing.campuses_included.set(campus_ids)
        messages.success(request, 'Listing published successfully.')
        return redirect('listing_detail', pk=listing.pk)

    return render(request, 'exchange/listing_create.html', {
        'campuses': campuses,
    })


@login_required
def listing_detail(request, pk):
    listing = get_object_or_404(FranchiseListing, pk=pk)
    profile = request.user.profile

    is_seller = listing.seller_id == profile.pk
    user_campuses = get_user_campuses(request.user)
    can_make_offer = (
        not is_seller
        and user_campuses.exists()
        and listing.status == 'OPEN'
    )

    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        can_make_offer = (not is_seller) and listing.status == 'OPEN'

    my_offers = FranchiseOffer.objects.filter(
        listing=listing, buyer=profile
    ).order_by('-created_at')

    received_offers = None
    if is_seller:
        received_offers = FranchiseOffer.objects.filter(
            listing=listing
        ).select_related('buyer__user').order_by('-created_at')

    return render(request, 'exchange/listing_detail.html', {
        'listing': listing,
        'is_seller': is_seller,
        'can_make_offer': can_make_offer,
        'user_campuses': user_campuses,
        'my_offers': my_offers,
        'received_offers': received_offers,
    })


@login_required
def offer_create(request, pk):
    if request.method != 'POST':
        return redirect('listing_detail', pk=pk)

    listing = get_object_or_404(FranchiseListing, pk=pk, status='OPEN')
    profile = request.user.profile

    if listing.seller_id == profile.pk:
        messages.error(request, 'You cannot offer on your own listing.')
        return redirect('listing_detail', pk=pk)

    existing = FranchiseOffer.objects.filter(
        listing=listing, buyer=profile, status='PENDING'
    ).exists()
    if existing:
        messages.error(request, 'You already have a pending offer on this listing.')
        return redirect('listing_detail', pk=pk)



    FranchiseOffer.objects.create(
        listing=listing,
        buyer=profile,
        offer_amount_inr=request.POST.get('offer_amount') or 0,
        message=request.POST.get('message', '').strip(),
    )
    messages.success(request, 'Offer submitted successfully.')
    return redirect('listing_detail', pk=pk)


@login_required
def listing_close(request, pk):
    if request.method != 'POST':
        return redirect('listing_detail', pk=pk)
    profile = request.user.profile
    listing = get_object_or_404(
        FranchiseListing, pk=pk, seller=profile
    )
    listing.status = 'CLOSED'
    listing.save()
    FranchiseOffer.objects.filter(
        listing=listing, status='PENDING'
    ).update(status='WITHDRAWN')
    messages.success(request, 'Listing closed.')
    return redirect('exchange_home')


@login_required
def my_offers(request):
    profile = request.user.profile

    if request.method == 'POST':
        offer_id = request.POST.get('withdraw')
        if offer_id:
            offer = get_object_or_404(
                FranchiseOffer, pk=offer_id, buyer=profile, status='PENDING'
            )
            offer.status = 'WITHDRAWN'
            offer.save()
            messages.success(request, 'Offer withdrawn.')
            return redirect('my_offers')

    offers = FranchiseOffer.objects.filter(
        buyer=profile
    ).select_related('listing').order_by('-created_at')
    return render(request, 'exchange/my_offers.html', {'offers': offers})


@login_required
def received_offers(request):
    profile = request.user.profile
    offers = FranchiseOffer.objects.filter(
        listing__seller=profile
    ).select_related(
        'listing', 'buyer__user'
    ).order_by('-created_at')
    return render(request, 'exchange/received_offers.html', {'offers': offers})


@login_required
def offer_respond(request, pk):
    if request.method != 'POST':
        return redirect('received_offers')

    profile = request.user.profile
    offer = get_object_or_404(
        FranchiseOffer, pk=pk, listing__seller=profile
    )
    action = request.POST.get('action')

    if action == 'accept':
        offer.status = 'ACCEPTED'
        offer.responded_at = timezone.now()
        offer.save()
        offer.listing.status = 'CLOSED'
        offer.listing.save()
        offer.listing.campuses_included.all().update(owner=offer.buyer)
        FranchiseOffer.objects.filter(
            listing=offer.listing, status='PENDING'
        ).exclude(pk=offer.pk).update(status='REJECTED')
        messages.success(request, 'Offer accepted. Campus ownership transferred.')
    elif action == 'reject':
        offer.status = 'REJECTED'
        offer.responded_at = timezone.now()
        offer.save()
        messages.info(request, 'Offer rejected.')

    return redirect('received_offers')
