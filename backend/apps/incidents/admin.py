from django.contrib.gis import admin

from .models import Confirmation, Incident, IncidentEvent, Report, ScheduledOutage


@admin.register(Incident)
class IncidentAdmin(admin.GISModelAdmin):
    list_display = ("id", "type", "neighborhood", "status", "severity", "reports_count", "started_at")
    list_filter = ("type", "status", "severity")


@admin.register(Report)
class ReportAdmin(admin.GISModelAdmin):
    list_display = ("id", "type", "user", "neighborhood", "status", "reported_at")
    list_filter = ("type", "status")


admin.site.register(Confirmation)
admin.site.register(IncidentEvent)
admin.site.register(ScheduledOutage)
