from functools import wraps

from django.contrib import admin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .poster import METHOD, make_chart
from .results import load_results


def superuser_only(view):
    @wraps(view)
    def protected(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("admin:login"))
        if not (request.user.is_active and request.user.is_superuser):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return protected


@never_cache
@superuser_only
@require_safe
def dashboard(request):
    request.current_app = admin.site.name
    return render(request, "dashboard/index.html", {
        **admin.site.each_context(request),
        "title": "AI evaluation dashboard",
        "report": load_results(),
        "method": METHOD,
    })


@never_cache
@superuser_only
@require_safe
def chart(request, metric):
    if metric not in {"accuracy", "latency"}:
        raise Http404
    report = load_results()
    if report is None:
        raise Http404
    return HttpResponse(make_chart(report, metric), content_type="image/png")
