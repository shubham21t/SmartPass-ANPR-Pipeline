import cv2
import easyocr
import re

# Initialize Reader
reader = easyocr.Reader(['en'], gpu=False)

dict_char_to_int = {'O': '0', 'I': '1', 'J': '3', 'A': '4', 'G': '6', 'S': '5', 'B': '8', 'Z': '2', 'Q': '0', 'D': '0'}
dict_int_to_char = {'0': 'O', '1': 'I', '3': 'J', '4': 'A', '6': 'G', '5': 'S', '8': 'B', '2': 'Z', '9': 'P'}

def preprocess_plate(plate_img):
    """Advanced Image Enhancement for Maximum OCR Accuracy"""
    # 1. Enlarge image
    img = cv2.resize(plate_img, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
    # 2. Convert to Grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # 3. Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) - Makes text POP!
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    contrast = clahe.apply(gray)
    # 4. Bilateral Filter to remove noise but keep edges sharp
    bfilter = cv2.bilateralFilter(contrast, 11, 17, 17)
    return bfilter

def clean_ocr_text(text):
    """Strict Regex Formatter"""
    cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
    
    # Extract based on Indian State Codes
    state_codes = "AP|AR|AS|BR|CG|GA|GJ|HR|HP|JH|KA|KL|MP|MH|MN|ML|MZ|NL|OD|PB|RJ|SK|TN|TS|TR|UP|UK|WB|AN|CH|DN|DD|DL|JK|LA|LD|PY"
    match = re.search(rf"({state_codes})[A-Z0-9]{{7,8}}", cleaned)
    
    if match:
        plate = match.group(0)
    else:
        plate = cleaned[-10:] if len(cleaned) >= 10 else cleaned
        
    # Correct common OCR mistakes by position
    if len(plate) == 10:
        formatted = ""
        for i, char in enumerate(plate):
            if i in [0, 1, 4, 5]: formatted += dict_int_to_char.get(char, char)
            elif i in [2, 3, 6, 7, 8, 9]: formatted += dict_char_to_int.get(char, char)
            else: formatted += char
        return formatted
    elif len(plate) == 9:
        formatted = ""
        for i, char in enumerate(plate):
            if i in [0, 1, 4]: formatted += dict_int_to_char.get(char, char)
            elif i in [2, 3, 5, 6, 7, 8]: formatted += dict_char_to_int.get(char, char)
            else: formatted += char
        return formatted
        
    return plate

def extract_text(plate_img):
    processed_img = preprocess_plate(plate_img)
    results = reader.readtext(processed_img, detail=0)
    
    if results:
        raw_text = "".join(results)
        cleaned_text = clean_ocr_text(raw_text)
        
        # Plate must be 9 or 10 chars
        if 9 <= len(cleaned_text) <= 10:
            return cleaned_text, processed_img
            
    return None, processed_img