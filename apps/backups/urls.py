from django.urls import path
from apps.backups.views import BackupExportListView, BackupRestoreView

urlpatterns = [
    path("", BackupExportListView.as_view(), name="backup-list-export"),
    path("restore/", BackupRestoreView.as_view(), name="backup-restore"),
]
