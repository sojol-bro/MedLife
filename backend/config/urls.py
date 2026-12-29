from clinic import account
from django.urls import path
from django.contrib import admin
from clinic import api
from clinic import cms_api
from clinic import admin_auth
from clinic import directory_api

urlpatterns = [
    path("api/admin/session/", admin_auth.session),
    path("api/admin/login/", admin_auth.sign_in),
    path("api/admin/logout/", admin_auth.sign_out),
    path("api/cms/public/", cms_api.public),
    path("api/cms/media/", cms_api.media),
    path("api/cms/media/<int:pk>/", cms_api.media),
    path("api/cms/departments/", directory_api.departments),
    path("api/cms/doctors/", directory_api.doctors),
    path("api/cms/doctors/<int:pk>/", directory_api.doctor_detail),
    path("api/cms/staff/", directory_api.staff),
    path("api/cms/staff/<int:pk>/", directory_api.staff_detail),
    path("api/cms/<str:kind>/", cms_api.content),
    path("api/cms/<str:kind>/<int:pk>/", cms_api.content),
    path("api/support/", account.support),
    path("api/reset/",account.reset),path("api/profile/",account.profile),
    path("admin/", admin.site.urls),
    path("api/home/", api.home),
    path("api/auth/", api.auth),
    path("api/desk/", api.desk),
    path("api/change/", api.update),
    path("api/patients/", api.lookup),
]
