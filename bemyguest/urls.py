"""
URL configuration for bemyguest project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from allauth.account.views import SignupView
from django.urls import include, path
from django.views.generic import TemplateView

from features.recipes import views as recipe_views
from features.posts import views as post_views
from features.dashboard import views as dashboard_views

urlpatterns = [
    path("admin/dashboard/", dashboard_views.dashboard, name="dashboard"),
    path("admin/dashboard/<str:metric>.png", dashboard_views.chart, name="dashboard_chart"),
    path("admin/", admin.site.urls),
    path("user/", include("features.users.urls")),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/signup/", SignupView.as_view(template_name="signup.html"), name="account_signup"),
    path("accounts/", include("allauth.urls")),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("recipes/", recipe_views.recipe_list, name="recipes"),
    path("recipes/mine/", recipe_views.my_recipes, name="my_recipes"),
    path("recipes/create/", recipe_views.recipe_create, name="recipe_create"),
    path("recipes/suggestions/", recipe_views.recipe_suggestions, name="recipe_suggestions"),
    path("recipes/<int:pk>/", recipe_views.recipe_detail, name="recipe_detail"),
    path("recipes/<int:pk>/delete/", recipe_views.recipe_delete, name="recipe_delete"),

    path("posts/", post_views.gathering_list, name="posts"),
    path("posts/create/", post_views.gathering_create, name="gathering_create"),
    path("posts/mine/", post_views.my_gatherings, name="my_gatherings"),
    path("posts/<int:gathering_id>/", post_views.gathering_detail, name="gathering_detail"),
    path("posts/<int:gathering_id>/edit/", post_views.gathering_edit, name="gathering_edit"),
    path("posts/<int:gathering_id>/cancel/", post_views.gathering_cancel, name="gathering_cancel"),
    path("posts/<int:gathering_id>/delete/", post_views.gathering_delete, name="gathering_delete"),
    path("invitations/", TemplateView.as_view(template_name="invitations.html"), name="invitations"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)