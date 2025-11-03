from django.shortcuts import render
from .models import QRCode
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from django.core.files.storage import FileSystemStorage
from io import BytesIO
from django.core.files.base import ContentFile
from django.conf import settings
from pathlib import Path
import cv2

# -----------------------
# Generate QR Code
# -----------------------
def generate_qr(req):
    qr_image_url = None

    if req.method == 'POST':
        mobile_number = req.POST.get('mobile_number')
        data = req.POST.get('qr_data')

        # Validate mobile number
        if not mobile_number or len(mobile_number) != 10 or not mobile_number.isdigit():
            return render(req, 'scanner/generate.html', {'error': 'Invalid mobile number'})

        # Generate QR code content
        qr_content = f"{data}|{mobile_number}"

        # Create the QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_content)
        qr.make(fit=True)

        # Get the actual PIL Image object
        img = qr.make_image(fill_color="black", back_color="white").get_image()

        # Prepare storage path
        qr_storage_path = settings.MEDIA_ROOT / 'qr_codes'
        qr_storage_path.mkdir(parents=True, exist_ok=True)

        fs = FileSystemStorage(location=qr_storage_path, base_url='/media/qr_codes/')
        filename = f"{data}_{mobile_number}.png"

        # Remove old file if it exists
        file_path = qr_storage_path / filename
        if file_path.exists():
            file_path.unlink()

        # Save new QR image
        qr_image_io = BytesIO()
        img.save(qr_image_io, format='PNG')
        qr_image_io.seek(0)

        qr_image_content = ContentFile(qr_image_io.read(), name=filename)
        fs.save(filename, qr_image_content)
        qr_image_url = fs.url(filename)

        # Save QR metadata
        QRCode.objects.create(data=data, mobile_number=mobile_number)

    return render(req, 'scanner/generate.html', {'qr_image_url': qr_image_url})


# -----------------------
# Scan QR Code
# -----------------------
def scan_qr(req):
    result = None
    if req.method == 'POST' and req.FILES.get('qr_image'):
        mobile_number = req.POST.get('mobile_number')
        qr_image = req.FILES['qr_image']

        # Validate mobile number
        if not mobile_number or len(mobile_number) != 10 or not mobile_number.isdigit():
            return render(req, 'scanner/scan.html', {'error': 'Invalid mobile number'})

        fs = FileSystemStorage()
        filename = fs.save(qr_image.name, qr_image)
        image_path = Path(fs.location) / filename

        try:
            # Read the image with OpenCV
            image = cv2.imread(str(image_path))
            if image is None:
                result = "Could not read the uploaded image"
                return render(req, 'scanner/scan.html', {'result': result})

            # Detect and decode the QR code
            detector = cv2.QRCodeDetector()
            qr_content, points, _ = detector.detectAndDecode(image)

            if qr_content:
                qr_content = qr_content.strip()
                try:
                    qr_data, qr_mobile_number = qr_content.split('|')
                except ValueError:
                    result = "Invalid QR code format"
                    return render(req, 'scanner/scan.html', {'result': result})

                # Check if the QR code exists in the database
                qr_entry = QRCode.objects.filter(data=qr_data, mobile_number=qr_mobile_number).first()

                if qr_entry and qr_mobile_number == mobile_number:
                    result = 'Scan success: valid QR code for the provided mobile number'

                    # Delete QR entry from database
                    qr_entry.delete()

                    # Delete the saved QR code image
                    qr_image_path = settings.MEDIA_ROOT / 'qr_codes' / f"{qr_data}_{qr_mobile_number}.png"
                    if qr_image_path.exists():
                        qr_image_path.unlink()

                else:
                    result = "Scan failed: invalid QR code or mobile number mismatch"
            else:
                result = "No QR code detected in the image"

        except Exception as e:
            result = f"Error processing the image: {str(e)}"
        finally:
            # Delete the uploaded image
            if image_path.exists():
                image_path.unlink()

    return render(req, 'scanner/scan.html', {'result': result})
