from django.shortcuts import render
from .models import QRCode
import qrcode
from django.core.files.storage import FileSystemStorage
from io import BytesIO
from django.core.files.base import ContentFile
from django.conf import settings
from pathlib import Path
from pyzbar.pyzbar import decode
from PIL import Image
from pyzbar.pyzbar import zbar_library
# Create your views here.
def generate_qr(req):
    qr_image_url=None
    if req.method=='POST':
        mobile_number=req.POST.get('mobile_number')
        data=req.POST.get('qr_data')
        #validating the form 

        if not mobile_number or len(mobile_number) !=10 or not mobile_number.isdigit():
            return render(req,'scanner/generate.html',{'error':'Invalid mobile number'})
        #Generate the qr code image with data and mobile number
        qr_content=f"{data}|{mobile_number}"
        qr=qrcode.make(qr_content)
        qr_image_io=BytesIO()# Create a ByteIO stream
        qr.save(qr_image_io,format='PNG')#save the QR code to QR_image_io
        qr_image_io.seek(0)# Reset the position of the stream

        #Define the storage location for the QRcode images
        qr_storage_path=settings.MEDIA_ROOT / 'qr_codes'
        fs=FileSystemStorage(location=qr_storage_path,base_url='/media/qr_codes/')
        filename=f"{data}_{mobile_number}.png"
        qr_image_content=ContentFile(qr_image_io.read(),name=filename)
        file_path=fs.save(filename,qr_image_content)
        qr_image_url=fs.url(filename)

        #Save the qr code data and mobile number in database
        QRCode.objects.create(data=data,mobile_number=mobile_number)

    return render(req,'scanner/generate.html',{'qr_image_url':qr_image_url})

def scan_qr(req):
    result=None
    if req.method=='POST' and req.FILES.get('qr_image'):
        mobile_number=req.POST.get('mobile_number')
        qr_image=req.FILES['qr_image']
        
        if not mobile_number or len(mobile_number) !=10 or not mobile_number.isdigit():
            return render(req,'scanner/scan.html',{'error':'Invalid mobile number'})
        
        fs=FileSystemStorage()
        filename=fs.save(qr_image.name,qr_image)
        image_path=Path(fs.location)/filename

        try:
            #open the image and decode it
            image=Image.open(image_path)
            decoded_objects=decode(image)

            if decoded_objects:
                qr_content=decoded_objects[0].data.decode('utf-8').strip()
                qr_data,qr_mobile_number=qr_content.split('|')

                #Check if the data exist in the qr code model with provided mobile number
                qr_entry=QRCode.objects.filter(data=qr_data,mobile_number=qr_mobile_number).first()

                if qr_entry and qr_mobile_number==mobile_number:
                    result='scan sucess:valid qr code for the provided mobile number'

                    # Delete the specific qr code entry from database
                    qr_entry.delete()

                    #Delete the qr code image from the 'media/qr_codes 'directory
                    qr_image_path=settings.MEDIA_ROOT/ 'qr_codes'/ f"{qr_data}_{qr_image}.png"

                    if qr_image_path.exists():
                        qr_image_path.unlink()# Delete the qr code images

                    #Delete the  uploded image from the media folder
                    if image_path.exists():
                        image_path.unlink()

                else:
                    resul="scan failed:invalid qrcode or mobile number mismatch"
            else:
                result="no qr code detected in the image"
        except Exception as e:
            result=f"Error processing the image:{str(e)}"
        finally:
            # Ensure the uploaded image is deleted regardless  of the result
            if image_path.exists():
                        image_path.unlink()

    return render(req,'scanner/scan.html',{'result':result})