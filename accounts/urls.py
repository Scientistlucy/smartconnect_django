
from django.urls import path
from . import views

urlpatterns = [
    path('auth/google/', views.google_auth),
    path('register/', views.register, name='register'),   
    path('login/', views.login, name='login'),
]