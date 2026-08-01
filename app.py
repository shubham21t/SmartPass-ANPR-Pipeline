import streamlit as st
import cv2
import sqlite3
import threading
import queue
import time
from collections import Counter
from src.db import init_db, check_plate, log_entry
from src.detection import detect_plate
from src.processing import extract_text

init_db()

st.set_page_config(page_title="SmartPass Console", page_icon="🏢", layout="wide")

if 'total_scans' not in st.session_state: st.session_state.total_scans = 0
if 'granted' not in st.session_state: st.session_state.granted = 0
if 'denied' not in st.session_state: st.session_state.denied = 0

with st.sidebar:
    st.title("⚙️ Control Panel")
    run = st.toggle("Activate Camera Feed", value=False)
    st.divider()
    st.subheader("System Diagnostics")
    st.text("📡 Camera: " + ("Online" if run else "Offline"))
    st.text("⚡ Mode: 5-Sec Cooldown + Voting")

st.title("SmartPass Access Control")
col_m1, col_m2, col_m3 = st.columns(3)
metric_total = col_m1.empty()
metric_granted = col_m2.empty()
metric_denied = col_m3.empty()

def update_metrics():
    metric_total.metric("Total Scanned", st.session_state.total_scans)
    metric_granted.metric("Access Granted", st.session_state.granted)
    metric_denied.metric("Access Denied", st.session_state.denied)

update_metrics() 
st.divider()

col_cam, col_info = st.columns([7, 3], gap="large")
with col_cam: stframe = st.empty()
with col_info:
    status_card = st.empty()
    st.subheader("Recent Logs")
    log_table = st.empty()

def get_recent_logs():
    conn = sqlite3.connect('smartpass.db')
    cursor = conn.cursor()
    cursor.execute("SELECT plate_number, timestamp, status FROM access_logs ORDER BY log_id DESC LIMIT 8")
    rows = cursor.fetchall()
    conn.close()
    return [{"Plate": r[0], "Time": r[1].split(" ")[1], "Status": r[2]} for r in rows]

def render_logs(placeholder):
    logs = get_recent_logs()
    if not logs:
        placeholder.info("Awaiting vehicle data...")
        return
    md_table = "| Plate | Time | Status |\n|---|---|---|\n"
    for log in logs: md_table += f"| `{log['Plate']}` | {log['Time']} | {log['Status']} |\n"
    placeholder.markdown(md_table)

def draw_modern_box(frame, coords, text, status):
    x, y, w, h = coords
    color = (0, 255, 0) if status == "Authorized" else (0, 0, 255) if status == "Blacklisted" else (0, 255, 255)
    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
    cv2.rectangle(frame, (x, max(0, y - 30)), (x + w, y), color, -1)
    text_color = (255, 255, 255) if status == "Blacklisted" else (0, 0, 0)
    cv2.putText(frame, text, (x + 5, max(15, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2)
    return frame

if run:
    cap = cv2.VideoCapture(0)
    ocr_queue = queue.Queue()
    is_processing = [False]
    
    def background_ocr(img_crop):
        try:
            plate_text, _ = extract_text(img_crop)
            ocr_queue.put(plate_text) 
        except Exception:
            ocr_queue.put(None)
        finally:
            is_processing[0] = False

    # Status Variables
    current_text = "Scanning..."
    current_status = "Unknown"
    current_owner = None
    
    # Voting & Timer Variables
    plate_buffer = [] 
    locked_until = 0 # Holds the timestamp until which the system is locked (5 secs)
    
    frame_count = 0
    
    while cap.isOpened() and run:
        ret, frame = cap.read()
        if not ret: break
        frame_count += 1
        
        # Check if we are currently in the 5-second cooldown
        is_locked = time.time() < locked_until
        
        # If the cooldown just finished, reset the UI to Scanning
        if not is_locked and locked_until > 0:
            current_text = "Scanning..."
            current_status = "Unknown"
            current_owner = None
            plate_buffer.clear()
            locked_until = 0
        
        # Check Queue
        while not ocr_queue.empty():
            result = ocr_queue.get()
            
            if not is_locked: # Only process results if we aren't locked
                if result:
                    plate_buffer.append(result)
                    
                    # Keep buffer size manageable
                    if len(plate_buffer) > 5:
                        plate_buffer.pop(0)
                        
                    # VOTING: We need at least 2 matching reads to confirm accuracy
                    if len(plate_buffer) >= 2:
                        counter = Counter(plate_buffer)
                        top_plate, top_count = counter.most_common(1)[0]
                        
                        if top_count >= 2: # Found a solid consensus!
                            current_text = top_plate
                            current_status, current_owner = check_plate(current_text)
                            
                            # Log to DB
                            log_entry(current_text, current_status)
                            
                            # Update Metrics
                            st.session_state.total_scans += 1
                            if current_status == "Authorized": st.session_state.granted += 1
                            elif current_status == "Blacklisted": st.session_state.denied += 1
                            
                            # FREEZE THE SYSTEM FOR 5 SECONDS
                            locked_until = time.time() + 5 
                            plate_buffer.clear()
                else:
                    # If camera is empty, clear the buffer slowly
                    if len(plate_buffer) > 0:
                        plate_buffer.pop(0)
                    else:
                        current_text = "Scanning..."
                        current_status = "Unknown"

        cropped_plates, coords_list = detect_plate(frame)
        display_frame = frame.copy()
        
        for cropped_plate, coords in zip(cropped_plates, coords_list):
            # Only start OCR threads if we are NOT in cooldown
            if not is_processing[0] and not is_locked:
                is_processing[0] = True
                threading.Thread(target=background_ocr, args=(cropped_plate.copy(),)).start()
            
            txt = current_text if current_text != "Scanning..." else "Scanning..."
            
            # Show lock timer on screen during cooldown
            if is_locked:
                time_left = int(locked_until - time.time())
                txt = f"{current_text} (Next scan in {time_left}s)"
                
            display_frame = draw_modern_box(display_frame, coords, txt, current_status)
            
            if current_status == "Authorized":
                status_card.success(f"**ACCESS GRANTED**\n\nPlate: `{current_text}`\n\nOwner: {current_owner}")
            elif current_status == "Blacklisted":
                status_card.error(f"**ACCESS DENIED**\n\nPlate: `{current_text}`")
            elif current_text != "Scanning...":
                status_card.warning(f"**VISITOR DETECTED**\n\nPlate: `{current_text}`\n\nManual Check Required")
            else:
                status_card.info("Waiting for vehicle...")
                
        display_frame = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
        stframe.image(display_frame, channels="RGB", use_container_width=True)
        
        if frame_count % 15 == 0:
            render_logs(log_table)
            update_metrics()
            
    cap.release()
else:
    stframe.info("Camera offline.")
    render_logs(log_table)