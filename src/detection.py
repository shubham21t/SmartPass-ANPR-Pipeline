import cv2

def detect_plate(frame):
    """
    Fallback Detection: Bypasses CascadeClassifier to avoid Windows IT Policy blocks.
    Draws a static targeting box in the center of the camera feed.
    """
    h, w = frame.shape[:2]
    
    # Create a box in the center of the screen
    box_width, box_height = 400, 150
    x = int((w - box_width) / 2)
    y = int((h - box_height) / 2)
    
    # Crop that center box area
    cropped_plate = frame[y:y+box_height, x:x+box_width]
    
    return [cropped_plate], [(x, y, box_width, box_height)]