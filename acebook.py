"""
ACE Nailz - Appointment Booking System
A Streamlit calendar app for nail technician appointment management
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, time
import json
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import hashlib

# ============================================================================
# LEGACY SETTINGS - These are used as fallbacks if no settings.json exists
# All settings can be managed through the Admin panel once logged in
# ============================================================================

# Admin password for initial setup (change via Admin panel after first login)
ADMIN_PASSWORD = "acenailz2024"

# Specific time slots to block on certain days (managed via code for now)
# Format: {"YYYY-MM-DD": [("HH:MM", "HH:MM"), ...]}
BLOCKED_TIME_SLOTS = {
    # Example: "2025-02-14": [("12:00", "14:00")],  # Lunch break on Valentine's
}

# ============================================================================
# DATA STORAGE
# ============================================================================

DATA_FILE = "appointments.json"
SETTINGS_FILE = "settings.json"

# Default settings (used if no settings file exists)
DEFAULT_SETTINGS = {
    "admin_password": "acenailz2024",
    "email_settings": {
        "smtp_server": "smtp.gmail.com",
        "smtp_port": 587,
        "sender_email": "your-email@gmail.com",
        "sender_password": "your-app-password",
        "business_name": "ACE Nailz"
    },
    "slot_duration": 30,
    "buffer_time": 10,
    "cancellation_fee_percent": 50,
    "business_hours": {
        "Monday": {"available": True, "start_time": "09:00", "end_time": "18:00"},
        "Tuesday": {"available": True, "start_time": "09:00", "end_time": "18:00"},
        "Wednesday": {"available": True, "start_time": "10:00", "end_time": "20:00"},
        "Thursday": {"available": True, "start_time": "09:00", "end_time": "18:00"},
        "Friday": {"available": True, "start_time": "09:00", "end_time": "19:00"},
        "Saturday": {"available": True, "start_time": "10:00", "end_time": "16:00"},
        "Sunday": {"available": False, "start_time": "00:00", "end_time": "00:00"}
    },
    "blocked_dates": [
        "2025-01-01", "2025-12-25", "2025-12-26", "2025-07-04", "2025-11-27"
    ],
    "services": {
        "Manicure": {
            "price": 35.00,
            "duration": 45,
            "description": "Classic manicure with nail shaping, cuticle care, and polish",
            "color": "#FFB6C1",
            "active": True
        },
        "Gel Manicure": {
            "price": 50.00,
            "duration": 60,
            "description": "Long-lasting gel polish manicure with UV curing",
            "color": "#FF69B4",
            "active": True
        },
        "Pedicure": {
            "price": 45.00,
            "duration": 60,
            "description": "Relaxing pedicure with foot soak, exfoliation, and polish",
            "color": "#98D8C8",
            "active": True
        },
        "Gel Pedicure": {
            "price": 60.00,
            "duration": 75,
            "description": "Luxurious gel pedicure with extended massage",
            "color": "#7FCDCD",
            "active": True
        },
        "Mani + Pedi Combo": {
            "price": 70.00,
            "duration": 90,
            "description": "Classic manicure and pedicure combo",
            "color": "#DDA0DD",
            "active": True
        },
        "Brow Wax": {
            "price": 20.00,
            "duration": 15,
            "description": "Eyebrow shaping and waxing",
            "color": "#F0E68C",
            "active": True
        },
        "Brow Wax + Tint": {
            "price": 35.00,
            "duration": 30,
            "description": "Eyebrow waxing with color tinting",
            "color": "#DAA520",
            "active": True
        },
        "Acrylic Full Set": {
            "price": 75.00,
            "duration": 90,
            "description": "Full set of acrylic nail extensions",
            "color": "#E6E6FA",
            "active": True
        },
        "Acrylic Fill": {
            "price": 45.00,
            "duration": 60,
            "description": "Acrylic nail fill-in maintenance",
            "color": "#D8BFD8",
            "active": True
        },
        "Nail Art (per nail)": {
            "price": 5.00,
            "duration": 10,
            "description": "Custom nail art design per nail",
            "color": "#FFD700",
            "active": True
        }
    }
}

def load_settings():
    """Load settings from JSON file or return defaults"""
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                saved_settings = json.load(f)
                # Merge with defaults to ensure all keys exist
                merged = DEFAULT_SETTINGS.copy()
                merged.update(saved_settings)
                return merged
        except:
            return DEFAULT_SETTINGS.copy()
    return DEFAULT_SETTINGS.copy()

def save_settings(settings):
    """Save settings to JSON file"""
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)

def get_settings():
    """Get settings, using session state for current session"""
    if 'settings' not in st.session_state:
        st.session_state.settings = load_settings()
    return st.session_state.settings

def get_business_hours_as_time(settings):
    """Convert stored string times to time objects"""
    hours = {}
    for day, config in settings['business_hours'].items():
        start_parts = config['start_time'].split(':')
        end_parts = config['end_time'].split(':')
        hours[day] = {
            'available': config['available'],
            'start_time': time(int(start_parts[0]), int(start_parts[1])),
            'end_time': time(int(end_parts[0]), int(end_parts[1]))
        }
    return hours

def get_active_services(settings):
    """Get only active services"""
    return {k: v for k, v in settings['services'].items() if v.get('active', True)}

def load_appointments():
    """Load appointments from JSON file"""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}

def save_appointments(appointments):
    """Save appointments to JSON file"""
    with open(DATA_FILE, "w") as f:
        json.dump(appointments, f, indent=2)

def hash_password(password):
    """Hash password for comparison"""
    return hashlib.sha256(password.encode()).hexdigest()

# ============================================================================
# EMAIL FUNCTIONS
# ============================================================================

def send_email(to_email, subject, body):
    """Send email notification"""
    try:
        settings = get_settings()
        email_settings = settings.get('email_settings', {})
        
        msg = MIMEMultipart()
        msg['From'] = email_settings.get('sender_email', '')
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html'))
        
        with smtplib.SMTP(email_settings.get('smtp_server', 'smtp.gmail.com'), 
                         email_settings.get('smtp_port', 587)) as server:
            server.starttls()
            server.login(email_settings.get('sender_email', ''), 
                        email_settings.get('sender_password', ''))
            server.send_message(msg)
        return True
    except Exception as e:
        st.warning(f"Email could not be sent: {e}")
        return False

def send_confirmation_email(appointment):
    """Send booking confirmation email"""
    settings = get_settings()
    business_name = settings.get('email_settings', {}).get('business_name', 'ACE Nailz')
    cancellation_fee = settings.get('cancellation_fee_percent', 50)
    
    subject = f"Appointment Confirmation - {business_name}"
    body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; padding: 20px;">
        <h2 style="color: #FF69B4;">✨ Appointment Confirmed! ✨</h2>
        <p>Dear {appointment['client_name']},</p>
        <p>Your appointment has been successfully booked!</p>
        <div style="background: #FFF0F5; padding: 15px; border-radius: 10px; margin: 20px 0;">
            <p><strong>📅 Date:</strong> {appointment['date']}</p>
            <p><strong>⏰ Time:</strong> {appointment['time']}</p>
            <p><strong>💅 Service:</strong> {appointment['service']}</p>
            <p><strong>💰 Price:</strong> ${appointment['price']:.2f}</p>
            <p><strong>⏱️ Duration:</strong> {appointment['duration']} minutes</p>
        </div>
        <p><strong>Cancellation Policy:</strong> Cancellations require a {cancellation_fee}% fee unless approved by management.</p>
        <p>We look forward to seeing you!</p>
        <p style="color: #FF69B4;">💖 {business_name}</p>
    </body>
    </html>
    """
    return send_email(appointment['email'], subject, body)

def send_reminder_email(appointment):
    """Send 24-hour reminder email"""
    settings = get_settings()
    business_name = settings.get('email_settings', {}).get('business_name', 'ACE Nailz')
    cancellation_fee = settings.get('cancellation_fee_percent', 50)
    
    subject = f"Appointment Reminder - {business_name}"
    body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; padding: 20px;">
        <h2 style="color: #FF69B4;">⏰ Appointment Reminder ⏰</h2>
        <p>Dear {appointment['client_name']},</p>
        <p>This is a friendly reminder that your appointment is <strong>tomorrow</strong>!</p>
        <div style="background: #FFF0F5; padding: 15px; border-radius: 10px; margin: 20px 0;">
            <p><strong>📅 Date:</strong> {appointment['date']}</p>
            <p><strong>⏰ Time:</strong> {appointment['time']}</p>
            <p><strong>💅 Service:</strong> {appointment['service']}</p>
            <p><strong>💰 Price:</strong> ${appointment['price']:.2f}</p>
        </div>
        <p>Please arrive 5 minutes early. If you need to cancel, please note that a {cancellation_fee}% cancellation fee applies.</p>
        <p>See you soon!</p>
        <p style="color: #FF69B4;">💖 {business_name}</p>
    </body>
    </html>
    """
    return send_email(appointment['email'], subject, body)

def check_and_send_reminders():
    """Check for appointments tomorrow and send reminders"""
    appointments = load_appointments()
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    
    reminders_sent = 0
    for apt_id, apt in appointments.items():
        if apt['date'] == tomorrow and not apt.get('reminder_sent', False):
            if send_reminder_email(apt):
                apt['reminder_sent'] = True
                reminders_sent += 1
    
    if reminders_sent > 0:
        save_appointments(appointments)
    
    return reminders_sent

# ============================================================================
# AVAILABILITY FUNCTIONS
# ============================================================================

def get_available_slots(date, service_duration):
    """Get available time slots for a specific date and service duration"""
    settings = get_settings()
    business_hours = get_business_hours_as_time(settings)
    blocked_dates = settings.get('blocked_dates', [])
    slot_duration = settings.get('slot_duration', 30)
    buffer_time = settings.get('buffer_time', 10)
    
    date_str = date.strftime("%Y-%m-%d")
    day_name = date.strftime("%A")
    
    # Check if day is available
    day_config = business_hours.get(day_name, {})
    if not day_config.get('available', False):
        return []
    
    # Check if date is blocked
    if date_str in blocked_dates:
        return []
    
    # Get this day's specific hours
    start_time = day_config['start_time']
    end_time = day_config['end_time']
    
    # Generate all possible slots
    slots = []
    current_time = datetime.combine(date, start_time)
    end_datetime = datetime.combine(date, end_time)
    
    while current_time + timedelta(minutes=service_duration) <= end_datetime:
        slots.append(current_time.strftime("%H:%M"))
        current_time += timedelta(minutes=slot_duration)
    
    # Remove blocked time slots for this date
    if date_str in BLOCKED_TIME_SLOTS:
        for block_start, block_end in BLOCKED_TIME_SLOTS[date_str]:
            slots = [s for s in slots if not (block_start <= s < block_end)]
    
    # Remove already booked slots (including buffer time)
    appointments = load_appointments()
    for apt_id, apt in appointments.items():
        if apt['date'] == date_str and apt.get('status', 'confirmed') == 'confirmed':
            apt_start = datetime.strptime(apt['time'], "%H:%M")
            # Add buffer time after the appointment
            apt_end = apt_start + timedelta(minutes=apt['duration'] + buffer_time)
            
            # Remove overlapping slots
            new_slots = []
            for slot in slots:
                slot_start = datetime.strptime(slot, "%H:%M")
                # New appointment also needs buffer time after it
                slot_end = slot_start + timedelta(minutes=service_duration + buffer_time)
                
                # Check if there's overlap (considering buffer on both sides)
                # New slot must end before existing starts, OR new slot must start after existing ends
                if slot_end.time() <= apt_start.time() or slot_start.time() >= apt_end.time():
                    new_slots.append(slot)
            slots = new_slots
    
    return slots

def is_slot_available(date_str, time_str, duration):
    """Check if a specific slot is available (including buffer time)"""
    date = datetime.strptime(date_str, "%Y-%m-%d").date()
    available_slots = get_available_slots(date, duration)
    return time_str in available_slots

# ============================================================================
# STREAMLIT UI
# ============================================================================

def main():
    # Page configuration
    st.set_page_config(
        page_title="ACE Nailz - Book Your Appointment",
        page_icon="💅",
        layout="wide"
    )
    
    # Custom CSS
    st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700&family=Poppins:wght@300;400;500;600&display=swap');
        
        .main {
            background: linear-gradient(135deg, #FFF0F5 0%, #FFE4E1 50%, #FFF5EE 100%);
        }
        
        h1, h2, h3 {
            font-family: 'Playfair Display', serif !important;
            color: #C71585 !important;
        }
        
        .stApp {
            font-family: 'Poppins', sans-serif;
        }
        
        .service-card {
            background: white !important;
            border-radius: 15px;
            padding: 20px;
            margin: 10px 0;
            box-shadow: 0 4px 15px rgba(199, 21, 133, 0.1);
            border-left: 4px solid #FF69B4;
            transition: transform 0.3s ease;
            color: #333 !important;
        }
        
        .service-card h4 {
            color: #C71585 !important;
        }
        
        .service-card p {
            color: #555 !important;
        }
        
        .service-card:hover {
            transform: translateY(-5px);
        }
        
        .price-tag {
            background: linear-gradient(135deg, #FF69B4, #FF1493);
            color: white;
            padding: 5px 15px;
            border-radius: 20px;
            font-weight: 600;
        }
        
        .time-slot {
            background: white;
            border: 2px solid #FFB6C1;
            border-radius: 10px;
            padding: 10px 15px;
            margin: 5px;
            cursor: pointer;
            transition: all 0.3s ease;
        }
        
        .time-slot:hover {
            background: #FF69B4;
            color: white;
            border-color: #FF69B4;
        }
        
        .header-container {
            text-align: center;
            padding: 20px;
            background: linear-gradient(135deg, #FF69B4 0%, #FF1493 100%);
            border-radius: 20px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(255, 105, 180, 0.3);
        }
        
        .header-container h1 {
            color: white !important;
            font-size: 3em;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
        }
        
        .appointment-card {
            background: white !important;
            border-radius: 15px;
            padding: 20px;
            margin: 10px 0;
            border-left: 5px solid #FF69B4;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
            color: #333 !important;
        }
        
        .appointment-card h4 {
            color: #C71585 !important;
        }
        
        .appointment-card p {
            color: #555 !important;
        }
        
        .appointment-card strong {
            color: #333 !important;
        }
        
        .cancel-btn {
            background: #DC143C;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 8px;
            cursor: pointer;
        }
        
        .success-msg {
            background: linear-gradient(135deg, #98FB98, #90EE90);
            padding: 20px;
            border-radius: 15px;
            text-align: center;
            color: #228B22;
            font-weight: 600;
        }
        
        div[data-testid="stForm"] {
            background: white !important;
            padding: 30px;
            border-radius: 20px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
        }
        
        div[data-testid="stForm"] label {
            color: #333 !important;
            font-weight: 500 !important;
        }
        
        div[data-testid="stForm"] p {
            color: #333 !important;
        }
        
        div[data-testid="stForm"] span {
            color: #333 !important;
        }
        
        .stButton > button {
            background: linear-gradient(135deg, #FF69B4, #FF1493) !important;
            color: white !important;
            border: none !important;
            border-radius: 25px !important;
            padding: 10px 30px !important;
            font-weight: 600 !important;
            transition: all 0.3s ease !important;
        }
        
        .stButton > button:hover {
            transform: scale(1.05) !important;
            box-shadow: 0 5px 20px rgba(255, 105, 180, 0.4) !important;
        }
    </style>
    """, unsafe_allow_html=True)
    
    # Header
    st.markdown("""
    <div class="header-container">
        <h1>💅 ACE Nailz 💅</h1>
        <p style="color: white; font-size: 1.2em;">Where Beauty Meets Excellence</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Navigation tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📅 Book Appointment", "🔍 View/Cancel Appointments", "💰 Services & Pricing", "⚙️ Admin"])
    
    # ============ TAB 1: BOOK APPOINTMENT ============
    with tab1:
        st.markdown("## 📅 Book Your Appointment")
        
        settings = get_settings()
        active_services = get_active_services(settings)
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.markdown("### Select Your Service")
            selected_service = st.selectbox(
                "Choose a service:",
                list(active_services.keys()),
                format_func=lambda x: f"{x} - ${active_services[x]['price']:.2f} ({active_services[x]['duration']} min)"
            )
            
            if selected_service:
                service_info = active_services[selected_service]
                st.markdown(f"""
                <div class="service-card" style="border-left-color: {service_info['color']};">
                    <h4 style="color: #C71585; margin-bottom: 10px;">{selected_service}</h4>
                    <p style="color: #555; margin-bottom: 10px;">{service_info['description']}</p>
                    <p><span class="price-tag">${service_info['price']:.2f}</span> <span style="color: #666; margin-left: 10px;">⏱️ {service_info['duration']} minutes</span></p>
                </div>
                """, unsafe_allow_html=True)
        
        with col2:
            st.markdown("### Select Date & Time")
            
            # Date picker (only future dates)
            min_date = datetime.now().date()
            max_date = min_date + timedelta(days=60)  # Allow booking up to 60 days ahead
            
            selected_date = st.date_input(
                "Choose a date:",
                min_value=min_date,
                max_value=max_date,
                value=min_date
            )
            
            # Check availability
            if selected_service and selected_date:
                service_duration = active_services[selected_service]['duration']
                available_slots = get_available_slots(selected_date, service_duration)
                
                if not available_slots:
                    day_name = selected_date.strftime("%A")
                    business_hours = get_business_hours_as_time(settings)
                    day_config = business_hours.get(day_name, {})
                    if not day_config.get('available', False):
                        st.warning(f"❌ We are closed on {day_name}s. Please select another date.")
                    elif selected_date.strftime("%Y-%m-%d") in settings.get('blocked_dates', []):
                        st.warning("❌ This date is blocked (holiday/vacation). Please select another date.")
                    else:
                        st.warning("❌ No available slots for this date. All appointments are booked.")
                else:
                    selected_time = st.selectbox(
                        "Choose a time:",
                        available_slots,
                        format_func=lambda x: datetime.strptime(x, "%H:%M").strftime("%I:%M %p")
                    )
        
        st.markdown("---")
        st.markdown("### Your Information")
        
        with st.form("booking_form"):
            col_a, col_b = st.columns(2)
            
            with col_a:
                client_name = st.text_input("Full Name *", placeholder="Jane Doe")
                client_email = st.text_input("Email Address *", placeholder="jane@example.com")
            
            with col_b:
                client_phone = st.text_input("Phone Number *", placeholder="(555) 123-4567")
                notes = st.text_area("Special Requests/Notes", placeholder="Any allergies or preferences?")
            
            submitted = st.form_submit_button("✨ Book Appointment ✨", use_container_width=True)
            
            if submitted:
                if not client_name or not client_email or not client_phone:
                    st.error("Please fill in all required fields (Name, Email, Phone).")
                elif not selected_service:
                    st.error("Please select a service.")
                elif not available_slots:
                    st.error("Please select a date with available slots.")
                else:
                    # Create appointment
                    appointments = load_appointments()
                    apt_id = f"{selected_date.strftime('%Y%m%d')}_{selected_time.replace(':', '')}_{hash_password(client_email)[:8]}"
                    
                    # Double-check availability
                    if not is_slot_available(selected_date.strftime("%Y-%m-%d"), selected_time, active_services[selected_service]['duration']):
                        st.error("Sorry, this slot was just booked. Please select another time.")
                    else:
                        appointment = {
                            "id": apt_id,
                            "client_name": client_name,
                            "email": client_email,
                            "phone": client_phone,
                            "service": selected_service,
                            "date": selected_date.strftime("%Y-%m-%d"),
                            "time": selected_time,
                            "duration": active_services[selected_service]['duration'],
                            "price": active_services[selected_service]['price'],
                            "notes": notes,
                            "booked_at": datetime.now().isoformat(),
                            "reminder_sent": False,
                            "status": "confirmed"
                        }
                        
                        appointments[apt_id] = appointment
                        save_appointments(appointments)
                        
                        # Send confirmation email
                        send_confirmation_email(appointment)
                        
                        st.markdown(f"""
                        <div class="success-msg">
                            <h3>🎉 Appointment Booked Successfully! 🎉</h3>
                            <p><strong>Service:</strong> {selected_service}</p>
                            <p><strong>Date:</strong> {selected_date.strftime('%B %d, %Y')}</p>
                            <p><strong>Time:</strong> {datetime.strptime(selected_time, '%H:%M').strftime('%I:%M %p')}</p>
                            <p><strong>Total:</strong> ${active_services[selected_service]['price']:.2f}</p>
                            <p>A confirmation email has been sent to {client_email}</p>
                            <p>You will receive a reminder 24 hours before your appointment.</p>
                        </div>
                        """, unsafe_allow_html=True)
                        st.balloons()
    
    # ============ TAB 2: VIEW/CANCEL APPOINTMENTS ============
    with tab2:
        st.markdown("## 🔍 View & Manage Appointments")
        
        settings = get_settings()
        cancellation_fee_percent = settings.get('cancellation_fee_percent', 50)
        
        search_email = st.text_input("Enter your email to find your appointments:", placeholder="jane@example.com")
        
        if search_email:
            appointments = load_appointments()
            user_appointments = {k: v for k, v in appointments.items() 
                               if v['email'].lower() == search_email.lower() and v['status'] == 'confirmed'}
            
            if not user_appointments:
                st.info("No appointments found for this email address.")
            else:
                st.markdown(f"### Found {len(user_appointments)} appointment(s)")
                
                for apt_id, apt in user_appointments.items():
                    apt_date = datetime.strptime(apt['date'], "%Y-%m-%d")
                    apt_time = datetime.strptime(apt['time'], "%H:%M")
                    
                    col1, col2, col3 = st.columns([2, 2, 1])
                    
                    with col1:
                        st.markdown(f"""
                        <div class="appointment-card">
                            <h4>💅 {apt['service']}</h4>
                            <p>📅 {apt_date.strftime('%B %d, %Y')}</p>
                            <p>⏰ {apt_time.strftime('%I:%M %p')}</p>
                            <p>⏱️ {apt['duration']} minutes</p>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    with col2:
                        st.markdown(f"""
                        <div class="appointment-card">
                            <p><strong>Price:</strong> ${apt['price']:.2f}</p>
                            <p><strong>Cancellation Fee:</strong> ${apt['price'] * cancellation_fee_percent / 100:.2f}</p>
                            <p><small>ID: {apt_id[:12]}...</small></p>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    with col3:
                        if st.button(f"❌ Cancel", key=f"cancel_{apt_id}"):
                            st.session_state[f"show_cancel_{apt_id}"] = True
                    
                    # Cancel dialog
                    if st.session_state.get(f"show_cancel_{apt_id}", False):
                        st.markdown("---")
                        st.warning(f"⚠️ **Cancellation Policy**: A {cancellation_fee_percent}% fee (${apt['price'] * cancellation_fee_percent / 100:.2f}) is required to cancel.")
                        
                        cancel_option = st.radio(
                            "Choose cancellation method:",
                            ["Pay cancellation fee", "Admin override (password required)"],
                            key=f"cancel_option_{apt_id}"
                        )
                        
                        if cancel_option == "Pay cancellation fee":
                            st.info(f"💳 Please pay ${apt['price'] * cancellation_fee_percent / 100:.2f} to complete cancellation.")
                            if st.button("✓ Confirm Payment & Cancel", key=f"confirm_cancel_{apt_id}"):
                                appointments[apt_id]['status'] = 'cancelled'
                                appointments[apt_id]['cancelled_at'] = datetime.now().isoformat()
                                appointments[apt_id]['cancellation_method'] = 'fee_paid'
                                save_appointments(appointments)
                                st.success("✅ Appointment cancelled. Cancellation fee has been processed.")
                                st.session_state[f"show_cancel_{apt_id}"] = False
                                st.rerun()
                        
                        else:
                            admin_pass = st.text_input("Enter admin password:", type="password", key=f"admin_pass_{apt_id}")
                            if st.button("🔓 Cancel with Admin Override", key=f"admin_cancel_{apt_id}"):
                                if admin_pass == settings.get('admin_password', 'acenailz2024'):
                                    appointments[apt_id]['status'] = 'cancelled'
                                    appointments[apt_id]['cancelled_at'] = datetime.now().isoformat()
                                    appointments[apt_id]['cancellation_method'] = 'admin_override'
                                    save_appointments(appointments)
                                    st.success("✅ Appointment cancelled with admin approval. No fee charged.")
                                    st.session_state[f"show_cancel_{apt_id}"] = False
                                    st.rerun()
                                else:
                                    st.error("❌ Incorrect admin password.")
                        
                        if st.button("← Go Back", key=f"back_{apt_id}"):
                            st.session_state[f"show_cancel_{apt_id}"] = False
                            st.rerun()
                    
                    st.markdown("---")
    
    # ============ TAB 3: SERVICES & PRICING ============
    with tab3:
        st.markdown("## 💰 Our Services & Pricing")
        
        settings = get_settings()
        active_services = get_active_services(settings)
        cancellation_fee_percent = settings.get('cancellation_fee_percent', 50)
        
        st.markdown("""
        <style>
        .service-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 20px;
            padding: 20px 0;
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Group services by category
        nail_services = ["Manicure", "Gel Manicure", "Pedicure", "Gel Pedicure", "Mani + Pedi Combo", "Acrylic Full Set", "Acrylic Fill", "Nail Art (per nail)"]
        brow_services = ["Brow Wax", "Brow Wax + Tint"]
        
        st.markdown("### 💅 Nail Services")
        cols = st.columns(3)
        col_idx = 0
        for service_name in nail_services:
            if service_name in active_services:
                service = active_services[service_name]
                with cols[col_idx % 3]:
                    st.markdown(f"""
                    <div class="service-card" style="border-left-color: {service['color']};">
                        <h4 style="color: #C71585;">{service_name}</h4>
                        <p style="color: #666; font-size: 0.9em;">{service['description']}</p>
                        <p style="margin-top: 10px;">
                            <span class="price-tag">${service['price']:.2f}</span>
                            <span style="color: #888; margin-left: 10px;">⏱️ {service['duration']} min</span>
                        </p>
                    </div>
                    """, unsafe_allow_html=True)
                col_idx += 1
        
        st.markdown("### ✨ Brow Services")
        cols = st.columns(3)
        col_idx = 0
        for service_name in brow_services:
            if service_name in active_services:
                service = active_services[service_name]
                with cols[col_idx % 3]:
                    st.markdown(f"""
                    <div class="service-card" style="border-left-color: {service['color']};">
                        <h4 style="color: #C71585;">{service_name}</h4>
                        <p style="color: #666; font-size: 0.9em;">{service['description']}</p>
                        <p style="margin-top: 10px;">
                            <span class="price-tag">${service['price']:.2f}</span>
                            <span style="color: #888; margin-left: 10px;">⏱️ {service['duration']} min</span>
                        </p>
                    </div>
                    """, unsafe_allow_html=True)
                col_idx += 1
        
        # Show any custom services not in the predefined categories
        other_services = [s for s in active_services.keys() if s not in nail_services and s not in brow_services]
        if other_services:
            st.markdown("### ✨ Other Services")
            cols = st.columns(3)
            for i, service_name in enumerate(other_services):
                service = active_services[service_name]
                with cols[i % 3]:
                    st.markdown(f"""
                    <div class="service-card" style="border-left-color: {service['color']};">
                        <h4 style="color: #C71585;">{service_name}</h4>
                        <p style="color: #666; font-size: 0.9em;">{service['description']}</p>
                        <p style="margin-top: 10px;">
                            <span class="price-tag">${service['price']:.2f}</span>
                            <span style="color: #888; margin-left: 10px;">⏱️ {service['duration']} min</span>
                        </p>
                    </div>
                    """, unsafe_allow_html=True)
        
        st.markdown("---")
        st.markdown("### 📋 Cancellation Policy")
        st.markdown(f"""
        <div style="background: #FFF0F5; padding: 20px; border-radius: 15px; border-left: 4px solid #FF69B4;">
            <p style="color: #333; margin-bottom: 10px;">To cancel an appointment, a <strong style="color: #C71585;">{cancellation_fee_percent}% cancellation fee</strong> is required.</p>
            <p style="color: #333; margin-bottom: 10px;">This fee may be waived with management approval in special circumstances.</p>
            <p style="color: #333; margin: 0;">We appreciate at least 24 hours notice for cancellations when possible.</p>
        </div>
        """, unsafe_allow_html=True)
        
            # ============ TAB 4: ADMIN ============
    with tab4:
        st.markdown("## ⚙️ Admin Dashboard")
        
        settings = get_settings()
        admin_password = st.text_input("Enter admin password:", type="password", key="admin_login")
        
        if admin_password == settings.get('admin_password', 'acenailz2024'):
            st.success("✅ Admin access granted")
            
            # Admin sub-tabs
            admin_tab1, admin_tab2, admin_tab3, admin_tab4, admin_tab5, admin_tab6 = st.tabs([
                "📅 Appointments", "💅 Services", "🕐 Business Hours", "📆 Blocked Dates", "⚙️ General Settings", "📧 Email Settings"
            ])
            
            # ============ ADMIN TAB 1: APPOINTMENTS ============
            with admin_tab1:
                st.markdown("### 📅 Manage Appointments")
                
                # Send reminders button
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("📧 Send 24-Hour Reminders"):
                        reminders_sent = check_and_send_reminders()
                        if reminders_sent > 0:
                            st.success(f"✅ Sent {reminders_sent} reminder email(s)")
                        else:
                            st.info("No reminders to send today.")
                
                st.markdown("---")
                
                # View all appointments
                appointments = load_appointments()
                
                if appointments:
                    # Filter options
                    col1, col2 = st.columns(2)
                    with col1:
                        status_filter = st.selectbox("Filter by status:", ["All", "Confirmed", "Cancelled"])
                    with col2:
                        date_filter = st.date_input("Filter by date (optional):", value=None, key="admin_date_filter")
                    
                    filtered_appointments = appointments.copy()
                    
                    if status_filter != "All":
                        filtered_appointments = {k: v for k, v in filtered_appointments.items() 
                                                if v['status'].lower() == status_filter.lower()}
                    
                    if date_filter:
                        date_str = date_filter.strftime("%Y-%m-%d")
                        filtered_appointments = {k: v for k, v in filtered_appointments.items() 
                                                if v['date'] == date_str}
                    
                    if filtered_appointments:
                        # Convert to DataFrame for display
                        df_data = []
                        for apt_id, apt in filtered_appointments.items():
                            df_data.append({
                                "ID": apt_id[:12],
                                "Date": apt['date'],
                                "Time": apt['time'],
                                "Client": apt['client_name'],
                                "Email": apt['email'],
                                "Service": apt['service'],
                                "Price": f"${apt['price']:.2f}",
                                "Status": apt['status'].capitalize()
                            })
                        
                        df = pd.DataFrame(df_data)
                        df = df.sort_values(by=["Date", "Time"])
                        st.dataframe(df, use_container_width=True)
                        
                        # Export option
                        csv = df.to_csv(index=False)
                        st.download_button(
                            "📥 Export to CSV",
                            csv,
                            "appointments.csv",
                            "text/csv"
                        )
                        
                        st.markdown("---")
                        st.markdown("#### 🔧 Modify Appointment")
                        
                        apt_ids = list(filtered_appointments.keys())
                        selected_apt = st.selectbox("Select appointment to modify:", apt_ids, 
                                                   format_func=lambda x: f"{filtered_appointments[x]['client_name']} - {filtered_appointments[x]['date']} {filtered_appointments[x]['time']}")
                        
                        if selected_apt:
                            apt = filtered_appointments[selected_apt]
                            col1, col2, col3 = st.columns(3)
                            
                            with col1:
                                if apt['status'] == 'confirmed':
                                    if st.button("❌ Cancel (No Fee)", key="admin_cancel_apt"):
                                        appointments[selected_apt]['status'] = 'cancelled'
                                        appointments[selected_apt]['cancelled_at'] = datetime.now().isoformat()
                                        appointments[selected_apt]['cancellation_method'] = 'admin_override'
                                        save_appointments(appointments)
                                        st.success("Appointment cancelled!")
                                        st.rerun()
                                else:
                                    if st.button("✅ Restore Appointment", key="admin_restore_apt"):
                                        appointments[selected_apt]['status'] = 'confirmed'
                                        save_appointments(appointments)
                                        st.success("Appointment restored!")
                                        st.rerun()
                            
                            with col2:
                                if st.button("🗑️ Delete Permanently", key="admin_delete_apt"):
                                    del appointments[selected_apt]
                                    save_appointments(appointments)
                                    st.success("Appointment deleted!")
                                    st.rerun()
                    else:
                        st.info("No appointments match your filters.")
                else:
                    st.info("No appointments yet.")
                
                st.markdown("---")
                
                # Quick stats
                st.markdown("### 📊 Quick Stats")
                if appointments:
                    total_appointments = len([a for a in appointments.values() if a['status'] == 'confirmed'])
                    total_revenue = sum(a['price'] for a in appointments.values() if a['status'] == 'confirmed')
                    cancelled = len([a for a in appointments.values() if a['status'] == 'cancelled'])
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Confirmed Appointments", total_appointments)
                    with col2:
                        st.metric("Expected Revenue", f"${total_revenue:.2f}")
                    with col3:
                        st.metric("Cancelled", cancelled)
            
            # ============ ADMIN TAB 2: SERVICES ============
            with admin_tab2:
                st.markdown("### 💅 Manage Services")
                
                services = settings.get('services', {})
                
                # Add new service
                st.markdown("#### ➕ Add New Service")
                with st.form("add_service_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        new_service_name = st.text_input("Service Name")
                        new_service_price = st.number_input("Price ($)", min_value=0.0, step=5.0)
                        new_service_duration = st.number_input("Duration (minutes)", min_value=5, step=5, value=30)
                    with col2:
                        new_service_desc = st.text_area("Description")
                        new_service_color = st.color_picker("Color", "#FF69B4")
                    
                    if st.form_submit_button("➕ Add Service"):
                        if new_service_name and new_service_name not in services:
                            services[new_service_name] = {
                                "price": new_service_price,
                                "duration": new_service_duration,
                                "description": new_service_desc,
                                "color": new_service_color,
                                "active": True
                            }
                            settings['services'] = services
                            save_settings(settings)
                            st.session_state.settings = settings
                            st.success(f"✅ Added '{new_service_name}'!")
                            st.rerun()
                        elif new_service_name in services:
                            st.error("Service already exists!")
                        else:
                            st.error("Please enter a service name.")
                
                st.markdown("---")
                st.markdown("#### ✏️ Edit Existing Services")
                
                for service_name, service_data in services.items():
                    with st.expander(f"{'✅' if service_data.get('active', True) else '❌'} {service_name} - ${service_data['price']:.2f}"):
                        col1, col2 = st.columns(2)
                        with col1:
                            new_price = st.number_input(f"Price", value=float(service_data['price']), 
                                                       min_value=0.0, step=5.0, key=f"price_{service_name}")
                            new_duration = st.number_input(f"Duration (min)", value=int(service_data['duration']), 
                                                          min_value=5, step=5, key=f"dur_{service_name}")
                            is_active = st.checkbox("Active", value=service_data.get('active', True), key=f"active_{service_name}")
                        with col2:
                            new_desc = st.text_area(f"Description", value=service_data['description'], key=f"desc_{service_name}")
                            new_color = st.color_picker("Color", value=service_data.get('color', '#FF69B4'), key=f"color_{service_name}")
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            if st.button(f"💾 Save Changes", key=f"save_{service_name}"):
                                services[service_name] = {
                                    "price": new_price,
                                    "duration": new_duration,
                                    "description": new_desc,
                                    "color": new_color,
                                    "active": is_active
                                }
                                settings['services'] = services
                                save_settings(settings)
                                st.session_state.settings = settings
                                st.success(f"✅ Updated '{service_name}'!")
                                st.rerun()
                        with col2:
                            if st.button(f"🗑️ Delete Service", key=f"delete_{service_name}"):
                                del services[service_name]
                                settings['services'] = services
                                save_settings(settings)
                                st.session_state.settings = settings
                                st.success(f"Deleted '{service_name}'!")
                                st.rerun()
            
            # ============ ADMIN TAB 3: BUSINESS HOURS ============
            with admin_tab3:
                st.markdown("### 🕐 Business Hours")
                
                business_hours = settings.get('business_hours', {})
                
                days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
                
                for day in days:
                    day_config = business_hours.get(day, {"available": False, "start_time": "09:00", "end_time": "18:00"})
                    
                    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                    
                    with col1:
                        st.markdown(f"**{day}**")
                    
                    with col2:
                        is_open = st.checkbox("Open", value=day_config.get('available', False), key=f"open_{day}")
                    
                    with col3:
                        start_time_str = day_config.get('start_time', '09:00')
                        start_parts = start_time_str.split(':')
                        start_t = time(int(start_parts[0]), int(start_parts[1]))
                        new_start = st.time_input("Start", value=start_t, key=f"start_{day}")
                    
                    with col4:
                        end_time_str = day_config.get('end_time', '18:00')
                        end_parts = end_time_str.split(':')
                        end_t = time(int(end_parts[0]), int(end_parts[1]))
                        new_end = st.time_input("End", value=end_t, key=f"end_{day}")
                    
                    # Update in memory
                    business_hours[day] = {
                        "available": is_open,
                        "start_time": new_start.strftime("%H:%M"),
                        "end_time": new_end.strftime("%H:%M")
                    }
                
                if st.button("💾 Save Business Hours", key="save_hours"):
                    settings['business_hours'] = business_hours
                    save_settings(settings)
                    st.session_state.settings = settings
                    st.success("✅ Business hours updated!")
                    st.rerun()
            
            # ============ ADMIN TAB 4: BLOCKED DATES ============
            with admin_tab4:
                st.markdown("### 📆 Blocked Dates (Holidays/Vacations)")
                
                blocked_dates = settings.get('blocked_dates', [])
                
                # Add new blocked date
                col1, col2 = st.columns([2, 1])
                with col1:
                    new_blocked_date = st.date_input("Add a blocked date:", key="new_blocked_date")
                with col2:
                    st.markdown("")
                    st.markdown("")
                    if st.button("➕ Block This Date"):
                        date_str = new_blocked_date.strftime("%Y-%m-%d")
                        if date_str not in blocked_dates:
                            blocked_dates.append(date_str)
                            blocked_dates.sort()
                            settings['blocked_dates'] = blocked_dates
                            save_settings(settings)
                            st.session_state.settings = settings
                            st.success(f"✅ Blocked {date_str}")
                            st.rerun()
                        else:
                            st.warning("Date already blocked!")
                
                st.markdown("---")
                st.markdown("#### Currently Blocked Dates:")
                
                if blocked_dates:
                    for date_str in blocked_dates:
                        col1, col2 = st.columns([3, 1])
                        with col1:
                            try:
                                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                                st.markdown(f"📅 **{date_obj.strftime('%B %d, %Y')}** ({date_obj.strftime('%A')})")
                            except:
                                st.markdown(f"📅 **{date_str}**")
                        with col2:
                            if st.button("🗑️ Remove", key=f"remove_blocked_{date_str}"):
                                blocked_dates.remove(date_str)
                                settings['blocked_dates'] = blocked_dates
                                save_settings(settings)
                                st.session_state.settings = settings
                                st.rerun()
                else:
                    st.info("No blocked dates configured.")
            
            # ============ ADMIN TAB 5: GENERAL SETTINGS ============
            with admin_tab5:
                st.markdown("### ⚙️ General Settings")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("#### Scheduling")
                    new_slot_duration = st.number_input("Slot Duration (minutes)", 
                                                       value=settings.get('slot_duration', 30),
                                                       min_value=5, step=5)
                    new_buffer_time = st.number_input("Buffer Time Between Appointments (minutes)", 
                                                     value=settings.get('buffer_time', 10),
                                                     min_value=0, step=5)
                
                with col2:
                    st.markdown("#### Cancellation Policy")
                    new_cancel_fee = st.number_input("Cancellation Fee (%)", 
                                                    value=settings.get('cancellation_fee_percent', 50),
                                                    min_value=0, max_value=100, step=5)
                
                st.markdown("---")
                st.markdown("#### Security")
                
                new_password = st.text_input("New Admin Password", type="password", key="new_admin_pass")
                confirm_password = st.text_input("Confirm New Password", type="password", key="confirm_admin_pass")
                
                if st.button("💾 Save General Settings"):
                    settings['slot_duration'] = new_slot_duration
                    settings['buffer_time'] = new_buffer_time
                    settings['cancellation_fee_percent'] = new_cancel_fee
                    
                    if new_password:
                        if new_password == confirm_password:
                            settings['admin_password'] = new_password
                            st.success("✅ Password updated!")
                        else:
                            st.error("Passwords don't match!")
                            st.stop()
                    
                    save_settings(settings)
                    st.session_state.settings = settings
                    st.success("✅ General settings saved!")
                    st.rerun()
            
            # ============ ADMIN TAB 6: EMAIL SETTINGS ============
            with admin_tab6:
                st.markdown("### 📧 Email Settings")
                
                email_settings = settings.get('email_settings', {})
                
                new_business_name = st.text_input("Business Name", value=email_settings.get('business_name', 'ACE Nailz'))
                new_smtp_server = st.text_input("SMTP Server", value=email_settings.get('smtp_server', 'smtp.gmail.com'))
                new_smtp_port = st.number_input("SMTP Port", value=email_settings.get('smtp_port', 587), min_value=1)
                new_sender_email = st.text_input("Sender Email", value=email_settings.get('sender_email', ''))
                new_sender_password = st.text_input("Email Password/App Password", type="password", 
                                                   value=email_settings.get('sender_password', ''))
                
                st.info("💡 For Gmail, use an App Password instead of your regular password. Go to Google Account → Security → 2-Step Verification → App Passwords")
                
                if st.button("💾 Save Email Settings"):
                    settings['email_settings'] = {
                        'business_name': new_business_name,
                        'smtp_server': new_smtp_server,
                        'smtp_port': new_smtp_port,
                        'sender_email': new_sender_email,
                        'sender_password': new_sender_password
                    }
                    save_settings(settings)
                    st.session_state.settings = settings
                    st.success("✅ Email settings saved!")
                
                st.markdown("---")
                
                # Test email
                st.markdown("#### 📧 Test Email")
                test_email = st.text_input("Send test email to:", placeholder="test@example.com")
                if st.button("📤 Send Test Email"):
                    if test_email:
                        success = send_email(test_email, "Test Email - ACE Nailz", 
                                           "<h2>Test Email</h2><p>Your email settings are working correctly!</p>")
                        if success:
                            st.success(f"✅ Test email sent to {test_email}")
                    else:
                        st.error("Please enter an email address.")
        
        elif admin_password:
            st.error("❌ Incorrect password")
    
    # Footer with Business Hours (always visible)
    st.markdown("---")
    
    # Build business hours HTML from settings
    settings = get_settings()
    business_hours = settings.get('business_hours', {})
    
    hours_html = ""
    for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
        config = business_hours.get(day, {"available": False})
        if config.get('available', False):
            start_str = config.get('start_time', '09:00')
            end_str = config.get('end_time', '18:00')
            # Convert to 12-hour format
            try:
                start_t = datetime.strptime(start_str, "%H:%M").strftime('%I:%M %p').lstrip('0')
                end_t = datetime.strptime(end_str, "%H:%M").strftime('%I:%M %p').lstrip('0')
                hours_html += f"<span style='margin: 0 8px;'><strong>{day[:3]}</strong> {start_t}-{end_t}</span>"
            except:
                hours_html += f"<span style='margin: 0 8px;'><strong>{day[:3]}</strong> {start_str}-{end_str}</span>"
        else:
            hours_html += f"<span style='margin: 0 8px; color: #999;'><strong>{day[:3]}</strong> Closed</span>"
    
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #FF69B4 0%, #FF1493 100%); padding: 25px; border-radius: 20px; margin-top: 30px; box-shadow: 0 10px 30px rgba(255, 105, 180, 0.3);">
        <h3 style="color: white; text-align: center; margin-bottom: 15px; font-family: 'Playfair Display', serif;">🕐 Business Hours</h3>
        <div style="display: flex; flex-wrap: wrap; justify-content: center; color: white; font-size: 0.9em;">
            {hours_html}
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div style="text-align: center; color: #888; padding: 20px;">
        <p>💅 ACE Nailz - Where Beauty Meets Excellence 💅</p>
        <p style="font-size: 0.8em;">© 2025 ACE Nailz. All rights reserved.</p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()
    
