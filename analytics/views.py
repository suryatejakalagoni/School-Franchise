from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required


@login_required
def dashboard(request):
    # Legacy `/analytics/` endpoint — redirect into the role-aware dispatcher
    # in authentication.views.dashboard.
    return redirect('dashboard')
