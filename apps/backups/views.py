from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsBusinessOwner
from apps.backups.models import BackupHistory
from apps.backups.services import export_backup_bundle, restore_backup_bundle


class BackupExportListView(APIView):
    permission_classes = [IsBusinessOwner]

    def get(self, request):
        history = list(
            BackupHistory.objects.values(
                "id", "operation", "performed_by_role", "record_counts", "notes", "created_at"
            )[:25]
        )
        return Response({"history": history})

    def post(self, request):
        bundle = export_backup_bundle(request.user, request=request)
        return Response(bundle, status=status.HTTP_200_OK)


class BackupRestoreView(APIView):
    permission_classes = [IsBusinessOwner]

    def post(self, request):
        confirm = bool(request.data.get("confirm", False))
        bundle = request.data.get("bundle") or request.data
        result = restore_backup_bundle(bundle, request.user, confirm=confirm, request=request)
        return Response(result, status=status.HTTP_200_OK)
