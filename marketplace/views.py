from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.utils import timezone

# from .models import FranchiseListing, FranchiseOffer  # moved to authentication.models — Phase 3
from authentication.models import FranchiseListing, FranchiseOffer, Campus
from authentication.utils import require_roles


@login_required
def exchange_home(request):
    profile = request.user.userprofile

    active_listings = FranchiseListing.objects.filter(
        status='ACTIVE'
    ).select_related('seller__user', 'seller_campus')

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
    profile = request.user.userprofile
    listings = FranchiseListing.objects.filter(
        status='ACTIVE'
    ).exclude(seller=profile).select_related('seller_campus')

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
    profile = request.user.userprofile
    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        campuses = Campus.objects.all()
    else:
        campuses = Campus.objects.filter(owner=profile)

    if request.method == 'POST':
        campus_id = request.POST.get('seller_campus')
        campus = None
        if campus_id:
            campus = campuses.filter(pk=campus_id).first()

        listing = FranchiseListing.objects.create(
            seller=profile,
            seller_campus=campus,
            title=request.POST.get('title', '').strip(),
            description=request.POST.get('description', '').strip(),
            asking_price=request.POST.get('asking_price') or 0,
            listing_type=request.POST.get('listing_type', 'FOR_SALE'),
            branches_count=request.POST.get('branches_count') or 1,
            students_count=request.POST.get('students_count') or 0,
            staff_count=request.POST.get('staff_count') or 0,
            annual_revenue=request.POST.get('annual_revenue') or 0,
            years_operating=request.POST.get('years_operating') or 0,
            headquarters=request.POST.get('headquarters', '').strip(),
        )
        messages.success(request, 'Listing published successfully.')
        return redirect('listing_detail', pk=listing.pk)

    return render(request, 'exchange/listing_create.html', {
        'campuses': campuses,
    })


@login_required
def listing_detail(request, pk):
    listing = get_object_or_404(FranchiseListing, pk=pk)
    profile = request.user.userprofile

    # Increment view count
    FranchiseListing.objects.filter(pk=pk).update(
        views_count=models.F('views_count') + 1
    )

    is_seller = listing.seller_id == profile.pk
    user_campus = profile.campus
    can_make_offer = (
        not is_seller
        and user_campus is not None
        and listing.status == 'ACTIVE'
    )

    if profile.role == 'SUPERADMIN' or request.user.is_superuser:
        can_make_offer = (not is_seller) and listing.status == 'ACTIVE'
        if not user_campus:
            user_campus = Campus.objects.first()

    my_offers = FranchiseOffer.objects.filter(
        listing=listing, buyer=profile
    ).order_by('-created_at')

    received_offers = None
    if is_seller:
        received_offers = FranchiseOffer.objects.filter(
            listing=listing
        ).select_related('buyer__user', 'buyer_campus').order_by('-created_at')

    return render(request, 'exchange/listing_detail.html', {
        'listing': listing,
        'is_seller': is_seller,
        'can_make_offer': can_make_offer,
        'user_campus': user_campus,
        'my_offers': my_offers,
        'received_offers': received_offers,
    })


@login_required
def offer_create(request, pk):
    if request.method != 'POST':
        return redirect('listing_detail', pk=pk)

    listing = get_object_or_404(FranchiseListing, pk=pk, status='ACTIVE')
    profile = request.user.userprofile

    if listing.seller_id == profile.pk:
        messages.error(request, 'You cannot offer on your own listing.')
        return redirect('listing_detail', pk=pk)

    existing = FranchiseOffer.objects.filter(
        listing=listing, buyer=profile, status='PENDING'
    ).exists()
    if existing:
        messages.error(request, 'You already have a pending offer on this listing.')
        return redirect('listing_detail', pk=pk)

    user_campus = profile.campus
    if (profile.role == 'SUPERADMIN' or request.user.is_superuser) and not user_campus:
        user_campus = Campus.objects.first()

    FranchiseOffer.objects.create(
        listing=listing,
        buyer=profile,
        buyer_campus=user_campus,
        offer_amount=request.POST.get('offer_amount') or 0,
        message=request.POST.get('message', '').strip(),
    )
    messages.success(request, 'Offer submitted successfully.')
    return redirect('listing_detail', pk=pk)


@login_required
def listing_close(request, pk):
    if request.method != 'POST':
        return redirect('listing_detail', pk=pk)
    profile = request.user.userprofile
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
    profile = request.user.userprofile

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
    profile = request.user.userprofile
    offers = FranchiseOffer.objects.filter(
        listing__seller=profile
    ).select_related(
        'listing', 'buyer__user', 'buyer_campus'
    ).order_by('-created_at')
    return render(request, 'exchange/received_offers.html', {'offers': offers})


@login_required
def offer_respond(request, pk):
    if request.method != 'POST':
        return redirect('received_offers')

    profile = request.user.userprofile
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
        FranchiseOffer.objects.filter(
            listing=offer.listing, status='PENDING'
        ).exclude(pk=offer.pk).update(status='REJECTED')
        messages.success(request, 'Offer accepted. Listing closed.')
    elif action == 'reject':
        offer.status = 'REJECTED'
        offer.responded_at = timezone.now()
        offer.save()
        messages.info(request, 'Offer rejected.')

    return redirect('received_offers')
