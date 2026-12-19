from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from common.money import round2
from apps.accounts.models import User
from apps.audit.services import record_audit
from apps.billing.models import ActiveOrder, ActiveOrderItem, Bill, BillItem
from apps.billing.services import calculate_bill_totals
from apps.expenses.models import Expense, ExpenseCategory
from apps.expenses.services import FOOD_COST_CATEGORIES
from apps.hotels.models import (
    BillingSettings,
    DiningLocation,
    Hotel,
    HotelSettings,
    MenuCategory,
    MenuItem,
)
from apps.hotels.services import sync_dining_locations
from apps.invoices.models import SupplierInvoice, SupplierInvoiceItem
from apps.staff.models import AttendanceRecord, Employee, SalaryRecord
from apps.staff.services import calculate_monthly_salary
from apps.suppliers.models import Supplier, SupplierQuote


class Command(BaseCommand):
    help = "Seed demonstration data for The Cedar Leaf Hotel & Bistro (development/demo only)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear existing business records before seeding demo data.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            ActiveOrderItem.objects.all().delete()
            ActiveOrder.objects.all().delete()
            BillItem.objects.all().delete()
            Bill.objects.all().delete()
            SupplierInvoiceItem.objects.all().delete()
            SupplierInvoice.objects.all().delete()
            Expense.objects.all().delete()
            SalaryRecord.objects.all().delete()
            AttendanceRecord.objects.all().delete()
            Employee.objects.all().delete()
            SupplierQuote.objects.all().delete()
            Supplier.objects.all().delete()
            MenuItem.objects.all().delete()
            MenuCategory.objects.all().delete()
            DiningLocation.objects.all().delete()

        # Users (demo PINs: owner=1234, staff=5678)
        owner, _ = User.objects.get_or_create(
            username="owner",
            defaults={"role": "owner", "display_name": "Business Owner", "is_staff": True},
        )
        owner.role = "owner"
        owner.set_pin("1234")
        owner.save()

        staff, _ = User.objects.get_or_create(
            username="staff",
            defaults={"role": "staff", "display_name": "Billing Staff"},
        )
        staff.role = "staff"
        staff.set_pin("5678")
        staff.save()

        hotel, _ = Hotel.objects.get_or_create(
            id=1,
            defaults={
                "name": "The Cedar Leaf Hotel & Bistro",
                "tagline": "Boutique Business Stay & All-Day Dining",
                "address": "42 Residency Road, Ashok Nagar, Bengaluru 560025",
                "gstin": "29AABCT4821M1Z5",
                "phone": "+91 80 4128 7900",
                "email": "desk@cedarleafhotel.in",
            },
        )
        HotelSettings.objects.update_or_create(
            hotel=hotel,
            defaults={"session_timeout_minutes": 30, "pin_configured": True},
        )
        BillingSettings.objects.update_or_create(
            hotel=hotel,
            defaults={
                "gst_rate_pct": Decimal("5.00"),
                "table_count": 24,
                "room_count": 18,
                "upi_id": "cedarleaf.bistro@okaxis",
                "bill_prefix": "CLH",
                "receipt_footer": "Thank you for dining at The Cedar Leaf. Room charges settle at checkout.",
            },
        )
        sync_dining_locations(hotel, 24, 18)

        sample_guests = {
            "loc-R-101": "Rohan Malhotra",
            "loc-R-103": "Priya Nair",
            "loc-R-104": "Vikramaditya Rao",
            "loc-R-201": "Ananya Deshmukh",
            "loc-R-204": "Siddharth Kulkarni",
            "loc-R-206": "Meera Krishnan",
            "loc-R-303": "Arjun Sengupta",
        }
        for loc_id, gname in sample_guests.items():
            DiningLocation.objects.filter(id=loc_id).update(guest_name=gname)

        categories = [
            ("cat-breakfast", "Breakfast", 1),
            ("cat-starters", "Starters", 2),
            ("cat-indian", "Indian Mains", 3),
            ("cat-continental", "Continental", 4),
            ("cat-breads", "Breads & Rice", 5),
            ("cat-beverages", "Beverages & Desserts", 6),
        ]
        for cid, cname, order in categories:
            MenuCategory.objects.update_or_create(id=cid, defaults={"name": cname, "sort_order": order})

        menu_items = [
            ("menu-1", "cat-breakfast", "Ghee Roast Masala Dosa", "Crisp rice crepe with spiced potato mash & chutneys", 220, "veg", ["Breakfast", "General"], "/src/assets/images/dish_breakfast_platter_1797519630939.jpg"),
            ("menu-2", "cat-breakfast", "Executive Continental Breakfast", "Two farm eggs any style, sourdough toast & fruit", 340, "non_veg", ["Breakfast"], "/src/assets/images/dish_breakfast_platter_1797519630939.jpg"),
            ("menu-3", "cat-breakfast", "Kesar Poha & Sprouts Bowl", "Flattened rice tempered with curry leaves & peanuts", 175, "veg", ["Breakfast"], ""),
            ("menu-4", "cat-breakfast", "Malabar Parotta & Veg Kurma", "Flaky layered flatbread with coconut cashew stew", 245, "veg", ["Breakfast", "Dinner"], ""),
            ("menu-5", "cat-starters", "Tandoori Paneer Tikka", "Char-grilled cottage cheese in Kashmiri chilli", 360, "veg", ["Lunch", "Dinner"], ""),
            ("menu-6", "cat-starters", "Pepper Chicken Roast", "South Indian style slow-tossed chicken morsels", 410, "non_veg", ["Lunch", "Dinner"], ""),
            ("menu-7", "cat-starters", "Crispy Lotus Stem & Honey Chilli", "Wok-tossed sliced lotus root with sesame", 320, "veg", ["Lunch", "Dinner"], ""),
            ("menu-8", "cat-starters", "Roasted Tomato & Basil Veloute", "Slow-roasted plum tomato soup with croutons", 210, "veg", ["Lunch", "Dinner", "General"], ""),
            ("menu-9", "cat-indian", "Paneer Butter Masala", "Cottage cheese cubes in velvety tomato gravy", 390, "veg", ["Lunch", "Dinner"], "/src/assets/images/dish_indian_mains_1797519628728.jpg"),
            ("menu-10", "cat-indian", "Cedar Leaf Butter Chicken", "Tandoor-roasted chicken tikka in makhani sauce", 460, "non_veg", ["Lunch", "Dinner"], "/src/assets/images/dish_indian_mains_1797519628728.jpg"),
            ("menu-11", "cat-indian", "Dal Tadka & Jeera Rice", "Yellow lentils tempered with cumin & ghee", 310, "veg", ["Lunch", "Dinner"], ""),
            ("menu-12", "cat-continental", "Herb Grilled Chicken Steak", "Rosemary jus, mashed potato & sauteed greens", 520, "non_veg", ["Lunch", "Dinner"], "/src/assets/images/dish_continental_grill_1797519627590.jpg"),
            ("menu-13", "cat-continental", "Truffle Mushroom Risotto", "Arborio rice simmered with wild mushrooms", 440, "veg", ["Lunch", "Dinner"], "/src/assets/images/dish_continental_grill_1797519627590.jpg"),
            ("menu-14", "cat-breads", "Garlic Butter Naan", "Clay-oven leavened bread brushed with garlic butter", 95, "veg", ["Lunch", "Dinner"], ""),
            ("menu-15", "cat-breads", "Subz Dum Biryani", "Aromatic basmati rice layered with vegetables", 360, "veg", ["Lunch", "Dinner"], ""),
            ("menu-16", "cat-beverages", "South Indian Filter Coffee", "Traditional brass-degara chicory coffee", 90, "beverage", ["Breakfast", "Lunch", "Dinner", "General"], "/src/assets/images/dish_beverage_dessert_1797519632783.jpg"),
            ("menu-17", "cat-beverages", "Fresh Lime & Mint Cooler", "Chilled sparkling citrus refresher", 130, "beverage", ["Breakfast", "Lunch", "Dinner", "General"], "/src/assets/images/dish_beverage_dessert_1797519632783.jpg"),
            ("menu-18", "cat-beverages", "Warm Gulab Jamun (2 pcs)", "Cardamom-scented khoya dumplings in syrup", 160, "veg", ["Lunch", "Dinner", "General"], "/src/assets/images/dish_beverage_dessert_1797519632783.jpg"),
        ]
        for mid, cid, name, desc, price, diet, periods, img in menu_items:
            MenuItem.objects.update_or_create(
                id=mid,
                defaults={
                    "category_id": cid,
                    "name": name,
                    "description": desc,
                    "price": Decimal(str(price)),
                    "dietary_type": diet,
                    "meal_periods": periods,
                    "is_available": True,
                    "image_url": img,
                },
            )

        today = timezone.localdate()

        suppliers = [
            ("sup-1", "Nandi Fresh Farms", "Karthik Gowda", "+91 98450 22114", "orders@nandifresh.in", "Vegetables & Produce", "KR Market Wholesale Hub, Bengaluru"),
            ("sup-2", "Deccan Dairy & Poultry", "Ramesh Shetty", "+91 98801 44510", "sales@deccandairy.in", "Dairy & Meat", "Indiranagar 100ft Rd, Bengaluru"),
            ("sup-3", "Malabar Spice & Grains", "Faisal Rahman", "+91 99002 77321", "trade@malabarspices.in", "Dry Goods & Spices", "Yeshwanthpur APMC Yard, Bengaluru"),
            ("sup-4", "Metro Hotel Supplies", "Deepak Jain", "+91 97411 88900", "b2b@metrohotel.in", "Packaging & Utilities", "Hosur Main Road, Bengaluru"),
        ]
        for sid, name, contact, phone, email, cat, addr in suppliers:
            Supplier.objects.update_or_create(
                id=sid,
                defaults={
                    "name": name,
                    "contact_person": contact,
                    "phone": phone,
                    "email": email,
                    "category": cat,
                    "address": addr,
                    "is_active": True,
                },
            )

        quotes = [
            ("sq-1", "sup-1", "Fresh Tomatoes", "kg", 38, 42),
            ("sq-2", "sup-3", "Fresh Tomatoes", "kg", 44, 44),
            ("sq-3", "sup-2", "Fresh Paneer", "kg", 340, 355),
            ("sq-4", "sup-1", "Fresh Paneer", "kg", 365, 365),
            ("sq-5", "sup-3", "Aged Basmati Rice", "kg", 112, 120),
            ("sq-6", "sup-4", "Aged Basmati Rice", "kg", 118, 120),
            ("sq-7", "sup-2", "Chicken Breast Boneless", "kg", 275, 290),
            ("sq-8", "sup-4", "Eco Takeaway Boxes", "pack", 190, 210),
        ]
        for qid, sid, item_name, unit, qprice, lprice in quotes:
            SupplierQuote.objects.update_or_create(
                id=qid,
                defaults={
                    "supplier_id": sid,
                    "item_name": item_name,
                    "unit": unit,
                    "quoted_price": Decimal(str(qprice)),
                    "last_purchase_price": Decimal(str(lprice)),
                    "effective_date": today - timedelta(days=2),
                },
            )

        if Expense.objects.count() == 0:
            expense_seeds = [
                (0, "Fresh Vegetables & Herbs Crate", 28, "kg", 48, "Ingredients & Produce", "Lunch", "sup-1", "Nandi Fresh Farms", "NF-2041"),
                (0, "Paneer & Cream Daily Supply", 12, "kg", 340, "Dairy, Poultry & Meat", "Dinner", "sup-2", "Deccan Dairy & Poultry", "DD-882"),
                (0, "Commercial LPG Cylinder Refill", 2, "cyl", 1850, "Gas & Utilities", "General", "sup-4", "Metro Hotel Supplies", "MH-509"),
                (1, "Chicken Breast & Farm Eggs", 16, "kg", 275, "Dairy, Poultry & Meat", "Dinner", "sup-2", "Deccan Dairy & Poultry", "DD-879"),
                (1, "Basmati Rice & Whole Spices", 25, "kg", 112, "Dry Goods & Spices", "Lunch", "sup-3", "Malabar Spice & Grains", "MS-114"),
                (2, "Breakfast Batter & Coconut", 18, "kg", 65, "Ingredients & Produce", "Breakfast", "sup-1", "Nandi Fresh Farms", "NF-2019"),
                (3, "Eco Takeaway Containers", 10, "pack", 190, "Packaging & Disposables", "General", "sup-4", "Metro Hotel Supplies", "MH-498"),
                (4, "Filter Coffee Powder & Milk", 20, "ltr", 72, "Dairy, Poultry & Meat", "Breakfast", "sup-2", "Deccan Dairy & Poultry", "DD-861"),
                (5, "Kitchen Deep-Clean Supplies", 4, "kit", 620, "Maintenance & Housekeeping", "General", "sup-4", "Metro Hotel Supplies", "MH-485"),
            ]
            for idx, (days_ago, desc, qty, unit, rate, cat, meal, sid, sname, inv_no) in enumerate(expense_seeds, start=1):
                cat_obj, _ = ExpenseCategory.objects.get_or_create(
                    name=cat, defaults={"is_food_cost": cat in FOOD_COST_CATEGORIES}
                )
                total = round2(Decimal(str(qty)) * Decimal(str(rate)))
                Expense.objects.create(
                    id=f"exp-seed-{idx}",
                    date=today - timedelta(days=days_ago),
                    description=desc,
                    quantity=Decimal(str(qty)),
                    unit=unit,
                    unit_rate=Decimal(str(rate)),
                    total_amount=total,
                    category=cat,
                    category_ref=cat_obj,
                    meal_association=meal,
                    supplier_id=sid,
                    supplier_name=sname,
                    invoice_number=inv_no,
                    created_by=owner,
                    created_by_role="owner",
                )

        if Bill.objects.count() == 0:
            bill_templates = [
                (0, "table", "T-04", "Arvind Nair", 3, "Breakfast", "UPI", [("menu-1", "Ghee Roast Masala Dosa", 220, 2), ("menu-16", "South Indian Filter Coffee", 90, 3)]),
                (0, "room_service", "R-101", "Rohan Malhotra", 2, "Lunch", "Card", [("menu-10", "Cedar Leaf Butter Chicken", 460, 1), ("menu-14", "Garlic Butter Naan", 95, 2), ("menu-17", "Fresh Lime & Mint Cooler", 130, 2)]),
                (0, "table", "T-09", "Sneha Kulkarni", 4, "Dinner", "UPI", [("menu-5", "Tandoori Paneer Tikka", 360, 1), ("menu-9", "Paneer Butter Masala", 390, 1), ("menu-15", "Subz Dum Biryani", 360, 2), ("menu-14", "Garlic Butter Naan", 95, 4)]),
                (1, "table", "T-02", "Karan Verma", 2, "Lunch", "Cash", [("menu-12", "Herb Grilled Chicken Steak", 520, 2), ("menu-17", "Fresh Lime & Mint Cooler", 130, 2)]),
                (1, "room_service", "R-201", "Ananya Deshmukh", 1, "Dinner", "Card", [("menu-13", "Truffle Mushroom Risotto", 440, 1), ("menu-18", "Warm Gulab Jamun (2 pcs)", 160, 1)]),
                (2, "table", "T-12", "Vikram Singh", 5, "Dinner", "UPI", [("menu-6", "Pepper Chicken Roast", 410, 2), ("menu-10", "Cedar Leaf Butter Chicken", 460, 2), ("menu-14", "Garlic Butter Naan", 95, 6)]),
                (3, "table", "T-05", "Divya Menon", 2, "Breakfast", "UPI", [("menu-2", "Executive Continental Breakfast", 340, 2), ("menu-16", "South Indian Filter Coffee", 90, 2)]),
                (4, "table", "T-07", "Prakash Joshi", 3, "Lunch", "Cash", [("menu-11", "Dal Tadka & Jeera Rice", 310, 2), ("menu-5", "Tandoori Paneer Tikka", 360, 1)]),
            ]
            for idx, (days_ago, stype, loc, gname, gcount, meal, pay, items) in enumerate(bill_templates, start=1):
                b_date = timezone.now() - timedelta(days=days_ago)
                date_stamp = b_date.strftime("%Y%m%d")
                bill_id = f"bill-seed-{idx}"
                bill_num = f"CLH-{date_stamp}-{100 + idx}"
                norm_items = [
                    {"menu_item_id": mid, "item_name": iname, "unit_price": Decimal(str(pr)), "quantity": q}
                    for mid, iname, pr, q in items
                ]
                calc = calculate_bill_totals(norm_items, "percent", Decimal("0"), Decimal("5.00"))
                b = Bill.objects.create(
                    id=bill_id,
                    bill_number=bill_num,
                    service_type=stype,
                    location_code=loc,
                    guest_name=gname,
                    guest_count=gcount,
                    meal_period=meal,
                    subtotal=calc["subtotal"],
                    discount_type="percent",
                    discount_value=Decimal("0.00"),
                    discount_amount=calc["discount_amount"],
                    taxable_amount=calc["taxable_amount"],
                    gst_rate_pct=Decimal("5.00"),
                    cgst_amount=calc["cgst_amount"],
                    sgst_amount=calc["sgst_amount"],
                    gst_amount=calc["gst_amount"],
                    total_amount=calc["total_amount"],
                    refunded_amount=Decimal("0.00"),
                    net_amount=calc["total_amount"],
                    payment_method=pay,
                    status="completed",
                    created_by=staff,
                    created_by_role="staff",
                    created_at=b_date,
                )
                for lidx, it in enumerate(norm_items, start=1):
                    BillItem.objects.create(
                        id=f"{bill_id}-item-{lidx}",
                        bill=b,
                        menu_item_id=it["menu_item_id"],
                        item_name=it["item_name"],
                        unit_price=it["unit_price"],
                        quantity=it["quantity"],
                        line_total=round2(it["unit_price"] * it["quantity"]),
                    )

        if SupplierInvoice.objects.count() == 0:
            inv = SupplierInvoice.objects.create(
                id="inv-seed-1",
                invoice_number="NF-2041",
                invoice_date=today,
                supplier_id="sup-1",
                supplier_name="Nandi Fresh Farms",
                subtotal=Decimal("1344.00"),
                tax_amount=Decimal("0.00"),
                total_amount=Decimal("1344.00"),
                capture_method="manual",
                ocr_status="manual_verified",
                created_by=owner,
                created_by_role="owner",
            )
            SupplierInvoiceItem.objects.create(
                id="inv-seed-1-line-1",
                invoice=inv,
                item_name="Fresh Vegetables & Herbs Crate",
                quantity=Decimal("28.00"),
                unit="kg",
                unit_price=Decimal("48.00"),
                line_total=Decimal("1344.00"),
            )

        employees = [
            ("emp-1", "CLH-01", "Chef Raghuveer Rao", "Executive Head Chef", "+91 98451 11201", "2022-04-10", 48000),
            ("emp-2", "CLH-02", "Suresh Babu", "Sous Chef", "+91 98451 11202", "2023-01-15", 32000),
            ("emp-3", "CLH-03", "Lakshmi Devi", "Senior Steward", "+91 98451 11203", "2023-06-01", 21000),
            ("emp-4", "CLH-04", "Manoj Kumar", "POS & Billing Cashier", "+91 98451 11204", "2024-02-12", 24000),
            ("emp-5", "CLH-05", "Anita Sharma", "Room Service Captain", "+91 98451 11205", "2023-09-18", 22500),
            ("emp-6", "CLH-06", "Imran Ali", "Kitchen Commis I", "+91 98451 11206", "2024-07-01", 18500),
        ]
        for eid, ecode, name, desig, phone, jdate, sal in employees:
            Employee.objects.update_or_create(
                id=eid,
                defaults={
                    "employee_code": ecode,
                    "name": name,
                    "designation": desig,
                    "phone": phone,
                    "joining_date": jdate,
                    "base_monthly_salary": Decimal(str(sal)),
                    "is_active": True,
                },
            )

        if AttendanceRecord.objects.count() == 0:
            for d_off in range(0, 5):
                d = today - timedelta(days=d_off)
                for idx, (eid, *_rest) in enumerate(employees):
                    st = "half_day" if (d_off == 2 and idx == 5) else "present"
                    AttendanceRecord.objects.create(
                        id=f"att-{eid}-{d.isoformat()}",
                        employee_id=eid,
                        date=d,
                        status=st,
                        marked_by=owner,
                        marked_by_role="owner",
                    )

        month_key = today.strftime("%Y-%m")
        if not SalaryRecord.objects.filter(employee_id="emp-1", month_key=month_key).exists():
            calc = calculate_monthly_salary(Decimal("48000"), 5, 0, 0, 26, Decimal("2000"))
            SalaryRecord.objects.create(
                id=f"sal-emp-1-{month_key}",
                employee_id="emp-1",
                month_key=month_key,
                base_monthly_salary=Decimal("48000.00"),
                working_days_in_month=26,
                present_days=5,
                half_days=0,
                absent_days=0,
                deduction_amount=calc["deduction_amount"],
                bonus_amount=Decimal("2000.00"),
                earned_salary=calc["earned_salary"],
                is_locked=True,
                locked_by=owner,
                locked_by_role="owner",
                locked_at=timezone.now(),
                notes="Demo seeded locked salary",
            )

        record_audit(
            actor=owner,
            actor_role="owner",
            module="backup",
            action="DEMO_DATA_SEEDED",
            entity_type="AppDatabase",
            entity_id="seed-v1",
            summary="Initialized Cedar Leaf Hotel & Bistro demonstration dataset",
        )
        self.stdout.write(self.style.SUCCESS("Successfully seeded Cedar Leaf Hotel & Bistro demo data."))
