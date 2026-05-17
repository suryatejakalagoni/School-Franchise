# School Franchise Management System

A comprehensive Django-based school franchise management system with features for managing branches, students, staff, attendance, fees, and documents.

## Features

- Branch management
- Student enrollment and profiles
- Staff management
- Attendance tracking
- Fee management and payments
- Document storage and management
- Analytics and reporting
- User authentication and authorization

## Installation

1. Clone the repository
2. Create a virtual environment: `python -m venv venv`
3. Activate virtual environment: `source venv/bin/activate` (Linux/Mac) or `venv\Scripts\activate` (Windows)
4. Install requirements: `pip install -r requirements.txt`
5. Run migrations: `python manage.py migrate`
6. Create superuser: `python manage.py createsuperuser`
7. Run server: `python manage.py runserver`

## Project Structure

- `authentication/` - User authentication system
- `branches/` - Branch management
- `students/` - Student management
- `staff/` - Staff management
- `attendance/` - Attendance tracking
- `fees/` - Fee management
- `documents/` - Document management
- `analytics/` - Analytics and reporting
