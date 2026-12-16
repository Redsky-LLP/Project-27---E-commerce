from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_safe

from .models import SyntheticListing


@csrf_exempt
@require_safe
def catalogue(request):
    listings = list(SyntheticListing.objects.all()[:20])
    return render(request, "preview/index.html", {"listings": listings})


@csrf_exempt
@require_safe
def live(request):
    return JsonResponse({"status": "alive"})


@csrf_exempt
@require_safe
def ready(request):
    try:
        SyntheticListing.objects.exists()
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})
