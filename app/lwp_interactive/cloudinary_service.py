import cloudinary
import cloudinary.uploader
import os
from dotenv import load_dotenv

load_dotenv()

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET")
)


def upload_image_to_cloudinary(file_path, public_id):
    result = cloudinary.uploader.upload(
        file_path,
        public_id=public_id,
        folder="context_viuals",
        resource_type="image",
        overwrite=True
    )

    return result["secure_url"]

def upload_generated_image_to_cloudinary(file_path, public_id):
    result = cloudinary.uploader.upload(
        file_path,
        public_id=public_id,
        folder="step_visuals",
        resource_type="image",
        overwrite=True,
        format="svg" 
    )

    return result["secure_url"]

def upload_interactive_image_to_cloudinary(file_path, public_id):
    result = cloudinary.uploader.upload(
        file_path,
        public_id=public_id,
        folder="interactive_visuals",
        resource_type="raw",
        overwrite=True
    )

    return result["secure_url"]

def upload_audio_to_cloudinary(file_path, public_id):
    result = cloudinary.uploader.upload(
    file_path,
    public_id=public_id,
    folder="interactive_audio",
    resource_type="video", 
    overwrite=True
    )

    return {
        "secure_url": result["secure_url"], 
        "public_id": result["public_id"] 
    } 

def get_audio_url(public_id: str) -> str:
    return cloudinary.CloudinaryImage(public_id).build_url(
        resource_type="video"
    )
