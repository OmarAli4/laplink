from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from . import views

app_name = 'shop'

urlpatterns = [
    path('', views.home, name='home'),
    path('home-tab/<slug:key>/', views.home_tab, name='home_tab'),
    path('catalog/', views.product_list, name='product_list'),
    path('catalog/<slug:category_slug>/',
         views.product_list,
         name='product_list_by_category'),
    path('catalog/<slug:category_slug>/<slug:subcategory_slug>/',
         views.product_list,
         name='product_list_by_subcategory'),
    path('brand/<slug:brand_slug>/', views.product_list, name='brand_detail'),
    path('product/<int:id>/<slug:slug>/',
         views.product_detail,
         name='product_detail'),
    path('recommender/<int:product_id>/',
         views.product_recommender,
         name='product_recommender'),
    path('about/', views.about, name='about'),
    path('shipping/', views.info_page, {'page': 'shipping'}, name='shipping'),
    path('returns/', views.info_page, {'page': 'returns'}, name='returns'),
    path('privacy/', views.info_page, {'page': 'privacy'}, name='privacy'),
    path('terms/', views.info_page, {'page': 'terms'}, name='terms'),
    path('shops/', views.branches, name='branches'),
    path('shops/<slug:slug>/', views.branch_detail, name='branch_detail'),
    
    # Auth
    path('login/', views.user_login, name='login'),
    path('register/', views.user_register, name='register'),
    path('password-reset/', views.PasswordReset.as_view(), name='password_reset'),
    path('password-reset/sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='shop/password_reset.html', extra_context={'step': 'sent'}), name='password_reset_done'),
    path('password-reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='shop/password_reset.html', extra_context={'step': 'confirm'},
        success_url=reverse_lazy('shop:password_reset_complete')), name='password_reset_confirm'),
    path('password-reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='shop/password_reset.html', extra_context={'step': 'complete'}), name='password_reset_complete'),
    path('logout/', views.user_logout, name='logout'),
    path('dashboard/', views.user_dashboard, name='dashboard'),
    
    # Wishlist
    path('wishlist/', views.wishlist_detail, name='wishlist_detail'),
    path('wishlist/toggle/<int:product_id>/', views.wishlist_toggle, name='wishlist_toggle'),

    # Search Live Autocomplete
    path('search/autocomplete/', views.search_autocomplete, name='search_autocomplete'),

    # Product Battle / Duel Arena
    path('battle/', views.product_battle, name='product_battle'),
    path('battle/specs/<int:product_id>/', views.battle_specs_api, name='battle_specs_api'),
    path('battle/ai-verdict/', views.battle_ai_verdict, name='battle_ai_verdict'),

    # AI Tech Finder
    path('tech-finder/chat/', views.tech_finder_chat, name='tech_finder_chat'),

    # Preview 404
    path('preview-404/', views.preview_404, name='preview_404'),
]

