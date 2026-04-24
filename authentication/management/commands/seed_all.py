"""Seed all EduCore data. Use --wipe to reset first."""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from authentication.models import (
    ROLE_OWNER, ROLE_STAFF, ROLE_STUDENT, ROLE_SUPERADMIN,
    Attendance, Broadcast, Campus, FeeType, FranchiseListing,
    FranchiseOffer, Grade, Payment, Staff, Student, UserProfile,
)

try:
    from tqdm import tqdm as _tqdm
    def progress(it, label=''):
        return _tqdm(it, desc=label, leave=False)
except ImportError:
    def progress(it, label=''):
        return it

SEED = 42


def _wipe():
    FranchiseOffer.objects.all().delete()
    for fl in FranchiseListing.objects.all():
        fl.campuses_included.clear()
    FranchiseListing.objects.all().delete()
    Broadcast.objects.all().delete()
    Attendance.objects.all().delete()
    Grade.objects.all().delete()
    Payment.objects.all().delete()
    FeeType.objects.all().delete()
    Staff.objects.all().delete()
    Student.objects.all().delete()
    Campus.objects.all().delete()
    User.objects.filter(is_superuser=False).delete()


def _weekdays(n):
    days, d = [], date.today() - timedelta(days=1)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    return sorted(days)


class Command(BaseCommand):
    help = 'Seed all EduCore data. Use --wipe to clear existing data first.'

    def add_arguments(self, parser):
        parser.add_argument('--wipe', action='store_true',
                            help='Delete all seeded data before seeding.')

    def handle(self, *args, **options):
        rng = random.Random(SEED)

        if options['wipe']:
            self.stdout.write('Wiping existing data...')
            _wipe()
            self.stdout.write(self.style.SUCCESS('  Wipe complete'))

        # ── Superadmin ─────────────────────────────────────────────────────────
        sa_user, created = User.objects.get_or_create(
            username='superadmin',
            defaults=dict(
                first_name='Super', last_name='Admin',
                is_staff=True, is_superuser=True,
            ),
        )
        if not sa_user.is_superuser:
            sa_user.is_superuser = True
            sa_user.is_staff = True
            sa_user.save()
        if created or not sa_user.check_password('admin1234'):
            sa_user.set_password('admin1234')
            sa_user.save()
        sa_profile, _ = UserProfile.objects.get_or_create(
            user=sa_user, defaults={'role': ROLE_SUPERADMIN},
        )
        if sa_profile.role != ROLE_SUPERADMIN:
            sa_profile.role = ROLE_SUPERADMIN
            sa_profile.save()

        # ── Owners ─────────────────────────────────────────────────────────────
        owner_specs = [
            ('owner_akshara',    'Priya', 'Sharma', '9876543210'),
            ('owner_horizon',    'Rahul', 'Mehta',  '9876543211'),
            ('owner_excellence', 'Sneha', 'Patel',  '9876543212'),
        ]
        owners = []
        for username, first, last, phone in owner_specs:
            u = User.objects.create_user(
                username, password='owner1234', first_name=first, last_name=last,
            )
            p, _ = UserProfile.objects.get_or_create(user=u, defaults={'role': ROLE_OWNER})
            p.role = ROLE_OWNER
            p.phone = phone
            p.save()
            owners.append(p)
        owner_001, owner_002, owner_003 = owners
        self.stdout.write(f'  Created 3 owners')

        # ── Real campuses (Akshara chain — owner_001) ──────────────────────────
        real_campus_specs = [
            ('Akshara Learning Centre Bengaluru', 'Bengaluru',
             'No. 12, MG Road, Bengaluru - 560001', '0802345678'),
            ('Akshara Learning Centre Mysuru', 'Mysuru',
             '45 Sayyaji Rao Road, Mysuru - 570001', '0821234567'),
            ('Akshara Learning Centre Hubli', 'Hubli',
             'Station Road, Hubli - 580020', '0836234567'),
        ]
        real_campuses = []
        for name, city, addr, phone in real_campus_specs:
            c = Campus.objects.create(
                name=name, city=city, owner=owner_001, address=addr, phone=phone,
            )
            real_campuses.append(c)
        self.stdout.write(f'  Created 3 real campuses')

        # ── Ghost campuses ─────────────────────────────────────────────────────
        ghost_specs = [
            # owner_001 (5)
            (owner_001, 'Sunrise Valley School Dharwad',    'Dharwad'),
            (owner_001, 'Sunrise Valley School Belgaum',    'Belgaum'),
            (owner_001, 'EduPath Vocational Centre Tumkur', 'Tumkur'),
            (owner_001, 'EduPath Vocational Centre Mandya', 'Mandya'),
            (owner_001, 'Rural Bright School Raichur',      'Raichur'),
            # owner_002 (6)
            (owner_002, 'Horizon International School Mumbai',     'Mumbai'),
            (owner_002, 'Horizon International School Pune',       'Pune'),
            (owner_002, 'Horizon International School Nagpur',     'Nagpur'),
            (owner_002, 'Horizon International School Nashik',     'Nashik'),
            (owner_002, 'Little Sprouts Preschool Thane',          'Thane'),
            (owner_002, 'Little Sprouts Preschool Aurangabad',     'Aurangabad'),
            # owner_003 (8)
            (owner_003, 'Excellence Academy Ahmedabad',    'Ahmedabad'),
            (owner_003, 'Excellence Academy Surat',        'Surat'),
            (owner_003, 'Excellence Academy Baroda',       'Baroda'),
            (owner_003, 'Excellence Academy Rajkot',       'Rajkot'),
            (owner_003, 'Budget Bright School Anand',      'Anand'),
            (owner_003, 'Budget Bright School Gandhinagar','Gandhinagar'),
            (owner_003, 'Knowledge Hub Jaipur',            'Jaipur'),
            (owner_003, 'Knowledge Hub Jodhpur',           'Jodhpur'),
        ]
        ghost_001, ghost_002, ghost_003 = [], [], []
        for owner, name, city in ghost_specs:
            c = Campus.objects.create(name=name, city=city, owner=owner)
            if owner is owner_001:
                ghost_001.append(c)
            elif owner is owner_002:
                ghost_002.append(c)
            else:
                ghost_003.append(c)
        self.stdout.write(f'  Created 19 ghost campuses')

        # ── Staff (5 per real campus = 15) ─────────────────────────────────────
        designation_specs = [
            ('Mathematics Teacher',       'Mathematics'),
            ('English Teacher',           'English, Literature'),
            ('Science Teacher',           'Physics, Chemistry, Biology'),
            ('Social Studies Teacher',    'History, Geography, Civics'),
            ('Physical Education Teacher','Physical Education'),
        ]
        STAFF_NAMES = [
            ('Anand','Kumar'), ('Meera','Nair'),     ('Suresh','Reddy'),
            ('Lakshmi','Iyer'),('Rajesh','Gupta'),   ('Kavitha','Menon'),
            ('Mohan','Das'),   ('Preethi','Rao'),    ('Venkat','Bhat'),
            ('Sunita','Joshi'),('Arun','Pillai'),    ('Deepa','Singh'),
            ('Kiran','Shah'),  ('Uma','Devi'),        ('Sanjay','Malik'),
        ]
        campus_staff_lists = []
        staff_name_idx = 0
        for campus in real_campuses:
            cs_list = []
            slug = campus.code.lower().replace('-', '_')
            for i, (desig, subj) in enumerate(designation_specs):
                first, last = STAFF_NAMES[staff_name_idx]
                u = User.objects.create_user(
                    f'staff_{slug}_{i+1}', password='staff1234',
                    first_name=first, last_name=last,
                )
                p, _ = UserProfile.objects.get_or_create(user=u, defaults={'role': ROLE_STAFF})
                p.role = ROLE_STAFF
                p.save()
                s = Staff.objects.create(user=u, campus=campus, designation=desig, subjects=subj)
                cs_list.append(s)
                staff_name_idx += 1
            campus_staff_lists.append(cs_list)
        self.stdout.write(f'  Created 15 staff')

        # ── Students (20 per real campus = 60) ────────────────────────────────
        FIRST_NAMES = [
            'Aarav','Aditi','Akash','Anika','Arjun','Avni','Dhruv','Diya',
            'Ishaan','Jiya','Kabir','Kavya','Krish','Lakshya','Meera',
            'Naina','Om','Priya','Rahul','Riya',
        ]
        LAST_NAMES = [
            'Sharma','Verma','Patel','Singh','Kumar','Mehta','Joshi',
            'Reddy','Nair','Iyer','Gupta','Das','Bhat','Rao','Pillai',
            'Shah','Menon','Devi','Malik','Chakraborty',
        ]
        campus_student_lists = []
        global_idx = 0
        for ci, campus in enumerate(real_campuses):
            cs_list = []
            slug = campus.code.lower().replace('-', '_')
            for j in range(20):
                first = FIRST_NAMES[j % len(FIRST_NAMES)]
                last = LAST_NAMES[(ci * 7 + j) % len(LAST_NAMES)]
                grade_lvl = 6 + (j % 5)
                u = User.objects.create_user(
                    f'student_{slug}_{j+1:02d}', password='student1234',
                    first_name=first, last_name=last,
                )
                p, _ = UserProfile.objects.get_or_create(user=u, defaults={'role': ROLE_STUDENT})
                p.role = ROLE_STUDENT
                p.save()
                dob = date(2010 - (grade_lvl - 6), rng.randint(1, 12), rng.randint(1, 28))
                s = Student.objects.create(
                    user=u, campus=campus, grade_level=grade_lvl,
                    section='A' if j < 10 else 'B',
                    roll_number=f'{j+1:03d}',
                    date_of_birth=dob,
                    guardian_name=f'{last} Parent',
                    guardian_phone=f'98765{global_idx:05d}',
                )
                cs_list.append(s)
                global_idx += 1
            campus_student_lists.append(cs_list)
        self.stdout.write(f'  Created 60 students')

        # ── Assign students to staff (M2M) ────────────────────────────────────
        for ci, cs_list in enumerate(campus_staff_lists):
            stu = campus_student_lists[ci]
            for st in cs_list:
                st.assigned_students.set(rng.sample(stu, min(4, len(stu))))

        # ── Attendance (60 × 10 = 600) ────────────────────────────────────────
        weekdays = _weekdays(10)
        att_pool = ['PRESENT'] * 85 + ['ABSENT'] * 10 + ['LATE'] * 5
        for ci, cs_stu in enumerate(campus_student_lists):
            marker = campus_staff_lists[ci][0]
            for student in progress(cs_stu, f'Attendance campus {ci+1}'):
                for day in weekdays:
                    Attendance.objects.create(
                        student=student, staff=marker, campus=student.campus,
                        date=day, status=rng.choice(att_pool),
                    )
        self.stdout.write(f'  Created {Attendance.objects.count()} attendance records')

        # ── Grades (60 × 2 = 120) ─────────────────────────────────────────────
        for ci, cs_stu in enumerate(campus_student_lists):
            math_t = campus_staff_lists[ci][0]
            eng_t  = campus_staff_lists[ci][1]
            for student in cs_stu:
                Grade.objects.create(
                    student=student, staff=math_t, campus=student.campus,
                    subject='Mathematics', score=Decimal(str(rng.randint(55, 98))),
                )
                Grade.objects.create(
                    student=student, staff=eng_t, campus=student.campus,
                    subject='English', score=Decimal(str(rng.randint(55, 98))),
                )
        self.stdout.write(f'  Created {Grade.objects.count()} grades')

        # ── Fee types (4 per campus = 12) ─────────────────────────────────────
        fee_defs = [
            ('Tuition Fee',     Decimal('12000.00')),
            ('Library Fee',     Decimal('500.00')),
            ('Sports Fee',      Decimal('800.00')),
            ('Examination Fee', Decimal('1500.00')),
        ]
        campus_fee_lists = []
        for campus in real_campuses:
            cf = [FeeType.objects.create(campus=campus, name=n, amount=a) for n, a in fee_defs]
            campus_fee_lists.append(cf)

        # ── Payments (60 × 4 = 240) ───────────────────────────────────────────
        pay_pool = ['PAID'] * 70 + ['PENDING'] * 20 + ['PARTIAL'] * 10
        for ci, cs_stu in enumerate(campus_student_lists):
            for student in cs_stu:
                for ft in campus_fee_lists[ci]:
                    status = rng.choice(pay_pool)
                    paid_on = (
                        date.today() - timedelta(days=rng.randint(1, 60))
                        if status == 'PAID' else None
                    )
                    amt = ft.amount if status != 'PARTIAL' else ft.amount / 2
                    Payment.objects.create(
                        student=student, fee_type=ft, campus=student.campus,
                        amount_paid=amt, status=status, paid_on=paid_on,
                    )
        self.stdout.write(f'  Created {Payment.objects.count()} payments')

        # ── Broadcasts (10) ───────────────────────────────────────────────────
        broadcast_specs = [
            (real_campuses[0], owner_001, 'ALL',
             'Welcome to Academic Year 2025–26',
             'We welcome all students and staff to a new academic year full of growth and opportunity.'),
            (real_campuses[0], owner_001, 'ALL',
             'Annual Sports Day — 15 May',
             'Annual Sports Day is scheduled for 15 May. All students must participate in at least one event.'),
            (real_campuses[0], owner_001, 'STAFF',
             'Staff Meeting — 28 April',
             'Mandatory staff meeting on 28 April at 4:00 PM in the main hall.'),
            (real_campuses[1], owner_001, 'STUDENTS',
             'Fee Reminder — April Term',
             'Please ensure April term fees are paid before 30 April to avoid a late penalty.'),
            (real_campuses[1], owner_001, 'ALL',
             'PTM Scheduled for 10 May',
             'Parent-Teacher Meeting scheduled for 10 May. Attendance is mandatory.'),
            (real_campuses[1], owner_001, 'STUDENTS',
             'Exam Schedule Published',
             'Unit test schedules have been published on the notice board. Prepare accordingly.'),
            (real_campuses[2], owner_001, 'ALL',
             'Library Timings Updated',
             'Library will now remain open until 5:30 PM on weekdays.'),
            (real_campuses[2], owner_001, 'STUDENTS',
             'Science Fair — 20 May',
             'Register for the Science Fair by 5 May. Prizes for the top 3 projects.'),
            (real_campuses[2], owner_001, 'ALL',
             'Holiday Notice — 1 May',
             'School will remain closed on 1 May (Labour Day). Classes resume 2 May.'),
            (real_campuses[0], owner_001, 'STAFF',
             'Digital Attendance Roll-out',
             'Digital attendance system goes live 1 May. Training session on 30 April at 3 PM.'),
        ]
        for campus, author, audience, title, body in broadcast_specs:
            Broadcast.objects.create(
                campus=campus, author=author, title=title, body=body, audience=audience,
            )
        self.stdout.write(f'  Created {Broadcast.objects.count()} broadcasts')

        # ── Franchise Listings (8) ────────────────────────────────────────────
        listing_specs = [
            dict(
                seller=owner_001,
                title='Akshara Learning Network — Karnataka Portfolio',
                network_name='Akshara Learning Network',
                segment='K12',
                campuses=real_campuses + [ghost_001[0]],
                geography='Karnataka — Bengaluru, Mysuru, Hubli, Dharwad',
                asking_price_inr=Decimal('45000000.00'),
                annual_revenue_inr=Decimal('18200000.00'),
                ebitda_inr=Decimal('5460000.00'),
                founded_year=2015,
                description=(
                    'Established K-12 franchise with four fully operational branches across Karnataka. '
                    'Strong parent NPS scores, CBSE-affiliated curriculum, proprietary digital assessment '
                    'platform. Consistent year-on-year 12% revenue growth. Ideal for an investor seeking '
                    'an education group with proven unit economics and a replicable model.'
                ),
                highlights='CBSE affiliated · 4 branches · Digital assessments · 12% YoY growth',
                status='OPEN',
                override_students=340, override_staff=28,
            ),
            dict(
                seller=owner_001,
                title='Sunrise Rural Education Trust — North Karnataka',
                network_name='Sunrise Rural Education Trust',
                segment='RURAL',
                campuses=[ghost_001[1], ghost_001[4]],
                geography='North Karnataka — Belgaum, Raichur',
                asking_price_inr=Decimal('8500000.00'),
                annual_revenue_inr=Decimal('3200000.00'),
                ebitda_inr=None,
                founded_year=2018,
                description=(
                    'Mission-driven rural school network serving underserved communities in North Karnataka. '
                    'Operates on a low-fee, high-volume model with government tie-ups for mid-day meal and '
                    'scholarship pipelines. Consistent enrolment growth driven by local trust and community '
                    'outreach. Suitable for an acquirer with CSR alignment or a government-aided expansion plan.'
                ),
                highlights='Rural segment · Government tie-ups · Low-fee model · Community trust',
                status='OPEN',
                override_students=420, override_staff=22,
            ),
            dict(
                seller=owner_001,
                title='EduPath Vocational Centres — Karnataka',
                network_name='EduPath Vocational Centres',
                segment='VOCATIONAL',
                campuses=[ghost_001[2], ghost_001[3]],
                geography='Karnataka — Tumkur, Mandya',
                asking_price_inr=Decimal('6000000.00'),
                annual_revenue_inr=Decimal('2800000.00'),
                ebitda_inr=Decimal('840000.00'),
                founded_year=2020,
                description=(
                    'Vocational training network focused on industry-ready skills: automotive, electronics, '
                    'and hospitality trades. Placement rate of 78% within 90 days of course completion. '
                    'Affiliated with the National Skill Development Corporation. Growing demand from district '
                    'employment exchanges.'
                ),
                highlights='NSDC affiliated · 78% placement rate · 2 centres · High demand trades',
                status='OPEN',
                override_students=190, override_staff=14,
            ),
            dict(
                seller=owner_002,
                title='Horizon International Schools — Maharashtra Network',
                network_name='Horizon International Schools',
                segment='INTERNATIONAL',
                campuses=ghost_002[:4],
                geography='Maharashtra — Mumbai, Pune, Nagpur, Nashik',
                asking_price_inr=Decimal('220000000.00'),
                annual_revenue_inr=Decimal('68000000.00'),
                ebitda_inr=Decimal('20400000.00'),
                founded_year=2010,
                description=(
                    'Premium international curriculum school group offering IB and Cambridge programmes '
                    'across four Tier-1 Maharashtra cities. Average annual fee per student: ₹2.8 lakh. '
                    'World-class infrastructure, ISO 9001:2015 certified operations, and a 15-year track '
                    'record. Rare opportunity to acquire a turnkey international school group with fully '
                    'accredited campuses and a waiting list of 600+ students.'
                ),
                highlights='IB & Cambridge · ISO 9001 · 15-year track record · 600+ waitlist',
                status='UNDER_OFFER',
                override_students=1840, override_staff=142,
            ),
            dict(
                seller=owner_002,
                title='Little Sprouts Pre-Primary Network — MMR',
                network_name='Little Sprouts Preschool Network',
                segment='PRE_PRIMARY',
                campuses=ghost_002[4:6],
                geography='Mumbai Metropolitan Region — Thane, Aurangabad',
                asking_price_inr=Decimal('14000000.00'),
                annual_revenue_inr=Decimal('5200000.00'),
                ebitda_inr=Decimal('1560000.00'),
                founded_year=2016,
                description=(
                    'Montessori-influenced preschool chain catering to young families in growing suburban '
                    'markets. Two campuses with combined capacity of 240 children. Strong social media '
                    'presence and a proven parent referral engine generating 40% of new admissions organically.'
                ),
                highlights='Montessori curriculum · 240 capacity · 40% referral admissions',
                status='OPEN',
                override_students=218, override_staff=18,
            ),
            dict(
                seller=owner_003,
                title='Excellence Premium Academies — Gujarat Portfolio',
                network_name='Excellence Premium Academies',
                segment='PREMIUM',
                campuses=ghost_003[:4],
                geography='Gujarat — Ahmedabad, Surat, Baroda, Rajkot',
                asking_price_inr=Decimal('180000000.00'),
                annual_revenue_inr=Decimal('52000000.00'),
                ebitda_inr=Decimal('15600000.00'),
                founded_year=2008,
                description=(
                    "Gujarat's leading premium school network with a 17-year legacy across four major cities. "
                    'CBSE top-100 ranked in 2023 and 2024. Alumni include state-level Olympiad medallists and '
                    'multiple IIT/IIM entrants annually. Average class size of 28 with a teacher-student ratio '
                    'of 1:18.'
                ),
                highlights='CBSE Top-100 · 17-year legacy · IIT/IIM alumni pipeline · 1:18 ratio',
                status='OPEN',
                override_students=2200, override_staff=122,
            ),
            dict(
                seller=owner_003,
                title='Budget Bright Schools — Affordable Segment Gujarat',
                network_name='Budget Bright Schools',
                segment='BUDGET',
                campuses=ghost_003[4:6],
                geography='Gujarat — Anand, Gandhinagar',
                asking_price_inr=Decimal('9800000.00'),
                annual_revenue_inr=Decimal('4100000.00'),
                ebitda_inr=Decimal('820000.00'),
                founded_year=2017,
                description=(
                    'Budget school group delivering quality primary education at below-market fee points '
                    '(₹8,000–12,000 per annum). Strong brand recall in semi-urban Gujarat. Highly cash-flow '
                    'positive due to low capex model. Suitable for a buyer targeting volume growth in the '
                    'high-demand affordable education segment.'
                ),
                highlights='Low-fee model · Cash-flow positive · Semi-urban Gujarat · High volume',
                status='OPEN',
                override_students=560, override_staff=38,
            ),
            dict(
                seller=owner_003,
                title='Knowledge Hub K-12 — Rajasthan Expansion',
                network_name='Knowledge Hub K-12',
                segment='K12',
                campuses=ghost_003[6:8],
                geography='Rajasthan — Jaipur, Jodhpur',
                asking_price_inr=Decimal('22000000.00'),
                annual_revenue_inr=Decimal('8400000.00'),
                ebitda_inr=Decimal('2100000.00'),
                founded_year=2014,
                description=(
                    "CBSE K-12 chain with a decade of operations in Rajasthan's top two cities. "
                    'Known for competitive exam coaching integration within the school curriculum — '
                    'JEE/NEET preparatory modules from Grade 9. Growing at 18% YoY on the back of '
                    'strong coaching brand association. Expansion-ready infrastructure.'
                ),
                highlights='JEE/NEET integration · 18% YoY growth · Decade-old brand · Expansion ready',
                status='OPEN',
                override_students=680, override_staff=52,
            ),
        ]

        horizon_listing = None
        for spec in listing_specs:
            campuses        = spec.pop('campuses')
            ov_students     = spec.pop('override_students')
            ov_staff        = spec.pop('override_staff')
            fl = FranchiseListing.objects.create(**spec)
            fl.campuses_included.set(campuses)
            fl.refresh_cached_counts()
            fl.total_students = ov_students
            fl.total_staff    = ov_staff
            fl.save(update_fields=['total_students', 'total_staff'])
            if fl.network_name == 'Horizon International Schools':
                horizon_listing = fl

        self.stdout.write(f'  Created {FranchiseListing.objects.count()} franchise listings')

        # ── Franchise Offer ───────────────────────────────────────────────────
        FranchiseOffer.objects.create(
            listing=horizon_listing,
            buyer=owner_003,
            offer_amount_inr=Decimal('38000000.00'),
            message=(
                'We are deeply interested in the Horizon International Schools portfolio. '
                'Our group has complementary operations in Gujarat and sees strong synergy '
                'with the Maharashtra network. Our offer stands at ₹3.8 Cr — we are open to '
                'structured earn-outs if required by the seller.'
            ),
            status='PENDING',
        )
        self.stdout.write(f'  Created 1 franchise offer')

        # Summary
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('--- Seed complete ---'))
        self.stdout.write(
            f'  Users      : {User.objects.count()} total'
            f' (1 superadmin, 3 owners, {Staff.objects.count()} staff, {Student.objects.count()} students)'
        )
        self.stdout.write(f'  Campuses   : {Campus.objects.count()} total (3 real, 19 ghost)')
        self.stdout.write(f'  Attendance : {Attendance.objects.count()} records')
        self.stdout.write(f'  Grades     : {Grade.objects.count()} records')
        self.stdout.write(
            f'  Fees       : {FeeType.objects.count()} fee types,'
            f' {Payment.objects.count()} payments'
        )
        self.stdout.write(f'  Broadcasts : {Broadcast.objects.count()}')
        self.stdout.write(
            f'  Listings   : {FranchiseListing.objects.count()},'
            f' Offers: {FranchiseOffer.objects.count()}'
        )
        self.stdout.write(self.style.SUCCESS('---------------------'))
