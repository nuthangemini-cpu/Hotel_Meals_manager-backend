from datetime import date, timedelta
from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.billing.models import Bill
from apps.billing.services import calculate_bill_totals
from apps.expenses.models import Expense
from apps.hotels.models import (
    BillingSettings,
    DiningLocation,
    Hotel,
    HotelSettings,
    MenuCategory,
    MenuItem,
)
from apps.staff.models import Employee, SalaryAdjustment, SalaryRecord
from apps.staff.services import calculate_monthly_salary
from apps.suppliers.models import Supplier, SupplierQuote


class HotelBackendTestSuite(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner", role="owner", display_name="Business Owner", pin="1234"
        )
        self.staff = User.objects.create_user(
            username="staff", role="staff", display_name="Billing Staff", pin="5678"
        )
        self.hotel = Hotel.objects.create(
            name="The Cedar Leaf Hotel & Bistro",
            address="42 Residency Road, Bengaluru",
            phone="+91 80 4128 7900",
            email="desk@cedarleafhotel.in",
        )
        HotelSettings.objects.create(hotel=self.hotel, session_timeout_minutes=30, pin_configured=True)
        BillingSettings.objects.create(
            hotel=self.hotel,
            gst_rate_pct=Decimal("5.00"),
            table_count=10,
            room_count=6,
            bill_prefix="CLH",
        )
        self.loc = DiningLocation.objects.create(
            id="loc-T-01",
            hotel=self.hotel,
            code="T-01",
            label="Table 1",
            service_type="table",
            capacity=4,
        )
        self.cat = MenuCategory.objects.create(id="cat-1", name="Mains", sort_order=1)
        self.menu_item = MenuItem.objects.create(
            id="menu-1",
            category=self.cat,
            name="Paneer Butter Masala",
            price=Decimal("400.00"),
            dietary_type="veg",
            meal_periods=["Lunch", "Dinner"],
            is_available=True,
        )
        self.supplier1 = Supplier.objects.create(
            id="sup-1",
            name="Nandi Fresh Farms",
            contact_person="Karthik",
            phone="9845022114",
            category="Produce",
        )
        self.supplier2 = Supplier.objects.create(
            id="sup-2",
            name="Deccan Dairy",
            contact_person="Ramesh",
            phone="9880144510",
            category="Dairy",
        )
        self.employee = Employee.objects.create(
            id="emp-1",
            employee_code="CLH-01",
            name="Chef Raghuveer",
            designation="Head Chef",
            phone="9845111201",
            joining_date=date(2024, 1, 1),
            base_monthly_salary=Decimal("26000.00"),
            is_active=True,
        )

    def _login_as(self, role: str, pin: str):
        return self.client.post("/api/v1/auth/login/", {"role": role, "pin": pin}, format="json")

    def test_authentication_and_pin_lockout(self):
        # Unauthenticated blocked
        res = self.client.get("/api/v1/billing/bills/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Wrong PIN increments attempts & locks out after 5 tries
        for _ in range(5):
            r = self._login_as("staff", "9999")
            self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

        # Even valid PIN fails while locked out
        r_locked = self._login_as("staff", "5678")
        self.assertEqual(r_locked.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("too many failed pin attempts", r_locked.data["message"].lower())

        # Owner can still log in and PIN hash is never exposed
        r_owner = self._login_as("owner", "1234")
        self.assertEqual(r_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(r_owner.data["user"]["role"], "owner")
        self.assertNotIn("pin_hash", r_owner.data["user"])

        # Second Owner created via centralized service / Django Admin can also log in
        from apps.accounts.services import create_or_update_pin_user

        owner2 = create_or_update_pin_user(
            username="owner_second", role="owner", pin="2468", display_name="Second Owner"
        )
        self.client.post("/api/v1/auth/logout/", {}, format="json")
        r_owner2 = self._login_as("owner", "2468")
        self.assertEqual(r_owner2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_owner2.data["user"]["username"], owner2.username)

        settings_res = self.client.get("/api/v1/hotel/settings/")
        self.assertEqual(settings_res.status_code, status.HTTP_200_OK)
        self.assertNotIn("owner_pin", settings_res.data)
        self.assertNotIn("staff_pin", settings_res.data)

    def test_staff_rbac_and_salary_redaction(self):
        self._login_as("staff", "5678")

        # Staff cannot access owner-only endpoints
        for url in (
            "/api/v1/staff/salaries/",
            "/api/v1/analytics/overview/",
            "/api/v1/reports/profit-loss/",
            "/api/v1/forecast/seven-day/",
            "/api/v1/audit-logs/",
            "/api/v1/backups/",
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Expected 403 for {url}")

        # Staff cannot patch hotel settings
        res_patch = self.client.patch("/api/v1/hotel/settings/", {"gst_rate_pct": 12}, format="json")
        self.assertEqual(res_patch.status_code, status.HTTP_403_FORBIDDEN)

        # Staff employee list must redact base_monthly_salary
        emp_res = self.client.get("/api/v1/staff/employees/")
        self.assertEqual(emp_res.status_code, status.HTTP_200_OK)
        self.assertNotIn("base_monthly_salary", emp_res.data[0])

        # Staff dashboard omits owner profit metrics
        dash_res = self.client.get("/api/v1/analytics/dashboard/")
        self.assertEqual(dash_res.status_code, status.HTTP_200_OK)
        self.assertIsNone(dash_res.data["analytics"]["operatingProfit"])
        self.assertIsNone(dash_res.data["analytics"]["proRatedSalaryExpense"])

    def test_billing_decimal_calculations_idempotency_cancel_refund(self):
        # Pure calculation check
        calc = calculate_bill_totals(
            [{"unit_price": Decimal("400.00"), "quantity": 2}],
            "percent",
            Decimal("10"),
            Decimal("5.00"),
        )
        self.assertEqual(calc["subtotal"], Decimal("800.00"))
        self.assertEqual(calc["discount_amount"], Decimal("80.00"))
        self.assertEqual(calc["taxable_amount"], Decimal("720.00"))
        self.assertEqual(calc["gst_amount"], Decimal("36.00"))
        self.assertEqual(calc["cgst_amount"], Decimal("18.00"))
        self.assertEqual(calc["sgst_amount"], Decimal("18.00"))
        self.assertEqual(calc["total_amount"], Decimal("756.00"))

        self._login_as("staff", "5678")

        # Client attempts to tamper with unit_price (1.00 instead of 400.00) -> server enforces 400.00
        payload = {
            "location_id": "loc-T-01",
            "service_type": "table",
            "location_code": "T-01",
            "guest_name": "Arvind",
            "guest_count": 2,
            "meal_period": "Lunch",
            "items": [{"menu_item_id": "menu-1", "name": "Paneer Butter Masala", "unit_price": 1.0, "quantity": 2}],
            "discount_type": "percent",
            "discount_value": 10,
            "payment_method": "UPI",
            "idempotency_key": "idem-bill-001",
        }
        r1 = self.client.post("/api/v1/billing/bills/", payload, format="json")
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r1.data["subtotal"], 800.0)
        self.assertEqual(r1.data["total_amount"], 756.0)
        bill_id = r1.data["id"]

        # Duplicate submission with same idempotency key does NOT create a second bill
        r2 = self.client.post("/api/v1/billing/bills/", payload, format="json")
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.data["id"], bill_id)
        self.assertEqual(Bill.objects.count(), 1)

        # Partial refund
        ref_res = self.client.post(
            f"/api/v1/billing/bills/{bill_id}/refund/",
            {"amount": 200, "reason": "Spilled beverage", "refund_method": "Cash"},
            format="json",
        )
        self.assertEqual(ref_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ref_res.data["status"], "partially_refunded")
        self.assertEqual(ref_res.data["net_amount"], 556.0)

        # Cancel bill
        can_res = self.client.post(
            f"/api/v1/billing/bills/{bill_id}/cancel/",
            {"reason": "Duplicate entry test"},
            format="json",
        )
        self.assertEqual(can_res.status_code, status.HTTP_200_OK)
        self.assertEqual(can_res.data["status"], "cancelled")
        self.assertEqual(can_res.data["net_amount"], 0.0)

    def test_expenses_and_invoice_upload(self):
        self._login_as("owner", "1234")
        exp_res = self.client.post(
            "/api/v1/expenses/",
            {
                "date": timezone.localdate().isoformat(),
                "description": "Tomatoes Crate",
                "quantity": 10,
                "unit": "kg",
                "unit_rate": 42.5,
                "category": "Ingredients & Produce",
                "meal_association": "Lunch",
                "supplier_id": "sup-1",
                "supplier_name": "Nandi Fresh Farms",
            },
            format="json",
        )
        self.assertEqual(exp_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(exp_res.data["total_amount"], 425.0)

        # Invoice with valid file upload
        fake_png = SimpleUploadedFile("bill.png", b"\x89PNG\r\n\x1a\nfakecontent", content_type="image/png")
        inv_res = self.client.post(
            "/api/v1/invoices/upload/",
            {
                "supplier_id": "sup-1",
                "invoice_number": "NF-9001",
                "invoice_date": timezone.localdate().isoformat(),
                "tax_amount": "25.00",
                "capture_method": "upload",
                "items": '[{"item_name":"Tomatoes","quantity":10,"unit":"kg","unit_price":42.5}]',
                "file": fake_png,
            },
            format="multipart",
        )
        self.assertEqual(inv_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(inv_res.data["total_amount"], 450.0)
        self.assertEqual(inv_res.data["ocr_status"], "pending_backend_ocr")

    def test_staff_attendance_salary_calculation_and_locking_security(self):
        self._login_as("owner", "1234")
        today = timezone.localdate()
        month_key = today.strftime("%Y-%m")

        # Mark 1 absent and 1 half-day
        self.client.post(
            "/api/v1/staff/attendance/",
            {"employee_id": "emp-1", "date": today.isoformat(), "status": "absent"},
            format="json",
        )
        self.client.post(
            "/api/v1/staff/attendance/",
            {"employee_id": "emp-1", "date": (today - timedelta(days=1)).isoformat(), "status": "half_day"},
            format="json",
        )

        # Save & lock salary
        sal_res = self.client.post(
            "/api/v1/staff/salaries/",
            {
                "employee_id": "emp-1",
                "month_key": month_key,
                "bonus_amount": 500,
                "working_days_in_month": 26,
            },
            format="json",
        )
        self.assertEqual(sal_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(sal_res.data["is_locked"])
        # Base 26000 / 26 = 1000/day. 1.5 absent eq => 1500 deduction. +500 bonus => 25000
        self.assertEqual(sal_res.data["deduction_amount"], 1500.0)
        self.assertEqual(sal_res.data["earned_salary"], 25000.0)

        # Cannot modify locked salary
        mod_locked = self.client.post(
            "/api/v1/staff/salaries/",
            {
                "employee_id": "emp-1",
                "month_key": month_key,
                "bonus_amount": 1000,
                "working_days_in_month": 26,
            },
            format="json",
        )
        self.assertEqual(mod_locked.status_code, status.HTTP_400_BAD_REQUEST)

        # Wrong PIN cannot unlock
        bad_unlock = self.client.post(
            "/api/v1/staff/salaries/unlock/",
            {"employee_id": "emp-1", "month_key": month_key, "pin": "0000"},
            format="json",
        )
        self.assertEqual(bad_unlock.status_code, status.HTTP_403_FORBIDDEN)

        # Correct Owner PIN unlocks
        good_unlock = self.client.post(
            "/api/v1/staff/salaries/unlock/",
            {"employee_id": "emp-1", "month_key": month_key, "pin": "1234"},
            format="json",
        )
        self.assertEqual(good_unlock.status_code, status.HTTP_200_OK)
        self.assertFalse(good_unlock.data["is_locked"])
        self.assertTrue(SalaryAdjustment.objects.filter(action="UNLOCKED").exists())

    def test_supplier_comparison_analytics_forecast_and_backups(self):
        self._login_as("owner", "1234")
        SupplierQuote.objects.create(
            id="sq-1",
            supplier=self.supplier1,
            item_name="Fresh Paneer",
            unit="kg",
            quoted_price=Decimal("340.00"),
            last_purchase_price=Decimal("360.00"),
            effective_date=timezone.localdate(),
        )
        SupplierQuote.objects.create(
            id="sq-2",
            supplier=self.supplier2,
            item_name="Fresh Paneer",
            unit="kg",
            quoted_price=Decimal("370.00"),
            last_purchase_price=Decimal("370.00"),
            effective_date=timezone.localdate(),
        )

        comp_res = self.client.get("/api/v1/suppliers/comparison/")
        self.assertEqual(comp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(comp_res.data["rows"]), 2)
        self.assertEqual(comp_res.data["rows"][0]["cheapestPrice"], 340.0)
        self.assertEqual(comp_res.data["rows"][1]["priceDifference"], 30.0)
        self.assertGreater(comp_res.data["potentialMonthlySavings"], 0)

        # Forecast (empty sales history returns insufficient_data without fabricated sales)
        fc_res = self.client.get("/api/v1/forecast/seven-day/")
        self.assertEqual(fc_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(fc_res.data["days"]), 7)
        self.assertEqual(fc_res.data["confidence_status"], "insufficient_data")
        self.assertEqual(fc_res.data["days"][0]["expected_sales"], 0.0)

        # Audit logs are immutable (POST/DELETE not allowed)
        self.assertEqual(
            self.client.post("/api/v1/audit-logs/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Backup export & restore
        exp_res = self.client.post("/api/v1/backups/", {}, format="json")
        self.assertEqual(exp_res.status_code, status.HTTP_200_OK)
        bundle = exp_res.data
        self.assertEqual(bundle["app"], "HotelMealsManager")

        # Restore without confirm fails
        bad_restore = self.client.post("/api/v1/backups/restore/", {"bundle": bundle}, format="json")
        self.assertEqual(bad_restore.status_code, status.HTTP_400_BAD_REQUEST)

        # Restore with confirm=True succeeds
        good_restore = self.client.post(
            "/api/v1/backups/restore/", {"confirm": True, "bundle": bundle}, format="json"
        )
        self.assertEqual(good_restore.status_code, status.HTTP_200_OK)
        self.assertTrue(good_restore.data["restored"])
        self.assertTrue(AuditLog.objects.filter(action="BACKUP_RESTORED").exists())
