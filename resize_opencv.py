import cv2
import sys

# Input and output file paths
input_file = 'App-Review.png'
output_file = 'App-Review-1260x2736-opencv.png'

# Target dimensions (width, height)
target_width = 1260
target_height = 2736

# Read the image
img = cv2.imread(input_file)

if img is None:
    print(f"Error: Could not read image from {input_file}")
    sys.exit(1)

# Get original dimensions
original_height, original_width = img.shape[:2]
print(f"Original dimensions: {original_width} x {original_height}")

# Resize the image
resized_img = cv2.resize(img, (target_width, target_height), interpolation=cv2.INTER_LANCZOS4)

# Save the resized image
cv2.imwrite(output_file, resized_img)

print(f"Image resized successfully!")
print(f"New dimensions: {target_width} x {target_height}")
print(f"Saved as: {output_file}")
