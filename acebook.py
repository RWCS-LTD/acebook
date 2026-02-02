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
# USER SETTINGS - CONFIGURE THESE VALUES
# ============================================================================

# Admin password for cancellation override (change this!)
ADMIN_PASSWORD = "acenailz2024"

# Email settings (configure with your SMTP provider)
EMAIL_SETTINGS = {
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "sender_email": "your-email@gmail.com",
    "sender_password": "your-app-password",  # Use app password for Gmail
    "business_name": "ACE Nailz"
}

# Slot duration for appointments (in minutes)
SLOT_DURATION = 30

# Buffer time between appointments (in minutes)
# This allows for cleanup/setup between clients
BUFFER_TIME = 10

# Business hours per day (24-hour format)
# Set "available" to False to close that day
# Each day has its own start_time and end_time for flexibility
BUSINESS_HOURS = {
    "Monday": {
        "available": True,
        "start_time": time(9, 0),   # 9:00 AM
        "end_time": time(18, 0)     # 6:00 PM
    },
    "Tuesday": {
        "available": True,
        "start_time": time(9, 0),   # 9:00 AM
        "end_time": time(18, 0)     # 6:00 PM
    },
    "Wednesday": {
        "available": True,
        "start_time": time(10, 0),  # 10:00 AM (late start)
        "end_time": time(20, 0)     # 8:00 PM (late night)
    },
    "Thursday": {
        "available": True,
        "start_time": time(9, 0),   # 9:00 AM
        "end_time": time(18, 0)     # 6:00 PM
    },
    "Friday": {
        "available": True,
        "start_time": time(9, 0),   # 9:00 AM
        "end_time": time(19, 0)     # 7:00 PM (extended)
    },
    "Saturday": {
        "available": True,
        "start_time": time(10, 0),  # 10:00 AM (late start)
        "end_time": time(16, 0)     # 4:00 PM (early close)
    },
    "Sunday": {
        "available": False,
        "start_time": time(0, 0),   # Closed
        "end_time": time(0, 0)      # Closed
    }
}

# Specific dates to block (holidays, vacations, etc.)
# Format: "YYYY-MM-DD"
BLOCKED_DATES = [
    "2025-01-01",  # New Year's Day
    "2025-12-25",  # Christmas
    "2025-12-26",  # Day after Christmas
    "2025-07-04",  # Independence Day
    "2025-11-27",  # Thanksgiving
]

# Specific time slots to block on certain days
# Format: {"YYYY-MM-DD": [("HH:MM", "HH:MM"), ...]}
BLOCKED_TIME_SLOTS = {
    # Example: "2025-02-14": [("12:00", "14:00")],  # Lunch break on Valentine's
}

# Services offered with pricing and duration
SERVICES = {
    "Manicure": {
        "price": 35.00,
        "duration": 45,  # minutes
        "description": "Classic manicure with nail shaping, cuticle care, and polish",
        "color": "#FFB6C1"
    },
    "Gel Manicure": {
        "price": 50.00,
        "duration": 60,
        "description": "Long-lasting gel polish manicure with UV curing",
        "color": "#FF69B4"
    },
    "Pedicure": {
        "price": 45.00,
        "duration": 60,
        "description": "Relaxing pedicure with foot soak, exfoliation, and polish",
        "color": "#98D8C8"
    },
    "Gel Pedicure": {
        "price": 60.00,
        "duration": 75,
        "description": "Luxurious gel pedicure with extended massage",
        "color": "#7FCDCD"
    },
    "Mani + Pedi Combo": {
        "price": 70.00,
        "duration": 90,
        "description": "Classic manicure and pedicure combo",
        "color": "#DDA0DD"
    },
    "Brow Wax": {
        "price": 20.00,
        "duration": 15,
        "description": "Eyebrow shaping and waxing",
        "color": "#F0E68C"
    },
    "Brow Wax + Tint": {
        "price": 35.00,
        "duration": 30,
        "description": "Eyebrow waxing with color tinting",
        "color": "#DAA520"
    },
    "Acrylic Full Set": {
        "price": 75.00,
        "duration": 90,
        "description": "Full set of acrylic nail extensions",
        "color": "#E6E6FA"
    },
    "Acrylic Fill": {
        "price": 45.00,
        "duration": 60,
        "description": "Acrylic nail fill-in maintenance",
        "color": "#D8BFD8"
    },
    "Nail Art (per nail)": {
        "price": 5.00,
        "duration": 10,
        "description": "Custom nail art design per nail",
        "color": "#FFD700"
    }
}

# Cancellation policy
CANCELLATION_FEE_PERCENT = 50  # Percentage of service fee required for cancellation

# ============================================================================
# DATA STORAGE
# ============================================================================

DATA_FILE = "appointments.json"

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
        msg = MIMEMultipart()
        msg['From'] = EMAIL_SETTINGS['sender_email']
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html'))
        
        with smtplib.SMTP(EMAIL_SETTINGS['smtp_server'], EMAIL_SETTINGS['smtp_port']) as server:
            server.starttls()
            server.login(EMAIL_SETTINGS['sender_email'], EMAIL_SETTINGS['sender_password'])
            server.send_message(msg)
        return True
    except Exception as e:
        st.warning(f"Email could not be sent: {e}")
        return False

def send_confirmation_email(appointment):
    """Send booking confirmation email"""
    subject = f"Appointment Confirmation - {EMAIL_SETTINGS['business_name']}"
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
        <p><strong>Cancellation Policy:</strong> Cancellations require a {CANCELLATION_FEE_PERCENT}% fee unless approved by management.</p>
        <p>We look forward to seeing you!</p>
        <p style="color: #FF69B4;">💖 {EMAIL_SETTINGS['business_name']}</p>
    </body>
    </html>
    """
    return send_email(appointment['email'], subject, body)

def send_reminder_email(appointment):
    """Send 24-hour reminder email"""
    subject = f"Appointment Reminder - {EMAIL_SETTINGS['business_name']}"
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
        <p>Please arrive 5 minutes early. If you need to cancel, please note that a {CANCELLATION_FEE_PERCENT}% cancellation fee applies.</p>
        <p>See you soon!</p>
        <p style="color: #FF69B4;">💖 {EMAIL_SETTINGS['business_name']}</p>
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
    date_str = date.strftime("%Y-%m-%d")
    day_name = date.strftime("%A")
    
    # Check if day is available
    day_config = BUSINESS_HOURS.get(day_name, {})
    if not day_config.get('available', False):
        return []
    
    # Check if date is blocked
    if date_str in BLOCKED_DATES:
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
        current_time += timedelta(minutes=SLOT_DURATION)
    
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
            apt_end = apt_start + timedelta(minutes=apt['duration'] + BUFFER_TIME)
            
            # Remove overlapping slots
            new_slots = []
            for slot in slots:
                slot_start = datetime.strptime(slot, "%H:%M")
                # New appointment also needs buffer time after it
                slot_end = slot_start + timedelta(minutes=service_duration + BUFFER_TIME)
                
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
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.markdown("### Select Your Service")
            selected_service = st.selectbox(
                "Choose a service:",
                list(SERVICES.keys()),
                format_func=lambda x: f"{x} - ${SERVICES[x]['price']:.2f} ({SERVICES[x]['duration']} min)"
            )
            
            if selected_service:
                service_info = SERVICES[selected_service]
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
                service_duration = SERVICES[selected_service]['duration']
                available_slots = get_available_slots(selected_date, service_duration)
                
                if not available_slots:
                    day_name = selected_date.strftime("%A")
                    day_config = BUSINESS_HOURS.get(day_name, {})
                    if not day_config.get('available', False):
                        st.warning(f"❌ We are closed on {day_name}s. Please select another date.")
                    elif selected_date.strftime("%Y-%m-%d") in BLOCKED_DATES:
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
                    if not is_slot_available(selected_date.strftime("%Y-%m-%d"), selected_time, SERVICES[selected_service]['duration']):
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
                            "duration": SERVICES[selected_service]['duration'],
                            "price": SERVICES[selected_service]['price'],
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
                            <p><strong>Total:</strong> ${SERVICES[selected_service]['price']:.2f}</p>
                            <p>A confirmation email has been sent to {client_email}</p>
                            <p>You will receive a reminder 24 hours before your appointment.</p>
                        </div>
                        """, unsafe_allow_html=True)
                        st.balloons()
    
    # ============ TAB 2: VIEW/CANCEL APPOINTMENTS ============
    with tab2:
        st.markdown("## 🔍 View & Manage Appointments")
        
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
                            <p><strong>Cancellation Fee:</strong> ${apt['price'] * CANCELLATION_FEE_PERCENT / 100:.2f}</p>
                            <p><small>ID: {apt_id[:12]}...</small></p>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    with col3:
                        if st.button(f"❌ Cancel", key=f"cancel_{apt_id}"):
                            st.session_state[f"show_cancel_{apt_id}"] = True
                    
                    # Cancel dialog
                    if st.session_state.get(f"show_cancel_{apt_id}", False):
                        st.markdown("---")
                        st.warning(f"⚠️ **Cancellation Policy**: A {CANCELLATION_FEE_PERCENT}% fee (${apt['price'] * CANCELLATION_FEE_PERCENT / 100:.2f}) is required to cancel.")
                        
                        cancel_option = st.radio(
                            "Choose cancellation method:",
                            ["Pay cancellation fee", "Admin override (password required)"],
                            key=f"cancel_option_{apt_id}"
                        )
                        
                        if cancel_option == "Pay cancellation fee":
                            st.info(f"💳 Please pay ${apt['price'] * CANCELLATION_FEE_PERCENT / 100:.2f} to complete cancellation.")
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
                                if admin_pass == ADMIN_PASSWORD:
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
        for i, service_name in enumerate(nail_services):
            if service_name in SERVICES:
                service = SERVICES[service_name]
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
        
        st.markdown("### ✨ Brow Services")
        cols = st.columns(3)
        for i, service_name in enumerate(brow_services):
            if service_name in SERVICES:
                service = SERVICES[service_name]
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
            <p style="color: #333; margin-bottom: 10px;">To cancel an appointment, a <strong style="color: #C71585;">{CANCELLATION_FEE_PERCENT}% cancellation fee</strong> is required.</p>
            <p style="color: #333; margin-bottom: 10px;">This fee may be waived with management approval in special circumstances.</p>
            <p style="color: #333; margin: 0;">We appreciate at least 24 hours notice for cancellations when possible.</p>
        </div>
        """, unsafe_allow_html=True)
        
            # ============ TAB 4: ADMIN ============
    with tab4:
        st.markdown("## ⚙️ Admin Dashboard")
        
        admin_password = st.text_input("Enter admin password:", type="password", key="admin_login")
        
        if admin_password == ADMIN_PASSWORD:
            st.success("✅ Admin access granted")
            
            # Send reminders button
            st.markdown("### 📧 Email Reminders")
            if st.button("Send 24-Hour Reminders"):
                reminders_sent = check_and_send_reminders()
                if reminders_sent > 0:
                    st.success(f"✅ Sent {reminders_sent} reminder email(s)")
                else:
                    st.info("No reminders to send today.")
            
            st.markdown("---")
            
            # View all appointments
            st.markdown("### 📅 All Appointments")
            appointments = load_appointments()
            
            if appointments:
                # Filter options
                col1, col2 = st.columns(2)
                with col1:
                    status_filter = st.selectbox("Filter by status:", ["All", "Confirmed", "Cancelled"])
                with col2:
                    date_filter = st.date_input("Filter by date (optional):", value=None)
                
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
        
        elif admin_password:
            st.error("❌ Incorrect password")
    
    # Footer with Business Hours (always visible)
    st.markdown("---")
    
    # Build business hours HTML
    hours_html = ""
    for day, config in BUSINESS_HOURS.items():
        if config['available']:
            start_str = config['start_time'].strftime('%I:%M %p').lstrip('0')
            end_str = config['end_time'].strftime('%I:%M %p').lstrip('0')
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
    