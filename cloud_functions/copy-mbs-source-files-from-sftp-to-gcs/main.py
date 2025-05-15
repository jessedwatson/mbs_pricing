
'''
Author: Mitas Ray
Date: 2025-04-03
Last Editor: Mitas Ray
Last Edit Date: 2025-04-03
Description: Copies the files from the MBS SFTP server to a GCS bucket. The procedure should run every Monday at 5am ET 
             since Mihai said that new files will be uploaded to the SFTP server at 4am ET (1am PT).
'''
import os
import paramiko
from datetime import datetime

from google.cloud import storage, secretmanager


# SFTP Configurations
SFTP_HOST = 'sftp.mbssource.com'
SFTP_PORT = 22
SFTP_REMOTE_DIR = '/'

GCS_BUCKET_NAME = 'mbssource-data'
GCS_DESTINATION_DIR = f"{datetime.now().strftime('%Y-%m-%d')}"

TEMP_DIR = "/tmp/temp_sftp"

PROJECT_ID = 'eng-reactor-287421'


TESTING = False    # set to `True` for local testing; this will call `main(...)` directly at the end of the script
if TESTING: os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = '/Users/mitas/ficc/ficc/mitas_creds.json'


def access_secret_version(secret_id, version_id='latest'):
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{PROJECT_ID}/secrets/{secret_id}/versions/{version_id}"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")


def cleanup_local_files(local_files: list):
    for file_path in local_files:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"Removed local file: {file_path}")
            except Exception as e:
                print(f"Error when removing file {file_path}. {type(e)}: {e}")
    try:
        os.rmdir(TEMP_DIR)
    except Exception as e:
        print(f"{type(e)}: removing {TEMP_DIR}: {e}. It may not exist or may not be empty.")


def download_files_from_sftp() -> list:
    sftp_username = access_secret_version('mbssource_ftp_username')
    sftp_password = access_secret_version('mbssource_ftp_password')
    transport = paramiko.Transport((SFTP_HOST, SFTP_PORT))
    transport.connect(username=sftp_username, password=sftp_password)
    sftp = paramiko.SFTPClient.from_transport(transport)

    local_files = []
    try:
        files = sftp.listdir(SFTP_REMOTE_DIR)
        os.makedirs(TEMP_DIR, exist_ok=True)

        for file_name in files:
            remote_path = os.path.join(SFTP_REMOTE_DIR, file_name)
            local_path = os.path.join(TEMP_DIR, file_name)
            sftp.get(remote_path, local_path)
            local_files.append(local_path)
            print(f"Downloaded {file_name} into {local_path}")
    except Exception as e:
        print(f"{type(e)} downloading files from SFTP: {e}")
        cleanup_local_files(local_files)    # Ensure we clean up any files that were partially downloaded
        local_files = []    # Return an empty list to indicate failure in downloading files
    finally:
        sftp.close()
        transport.close()

    print(f'Successfully downloaded {len(local_files)} files from {SFTP_HOST}{SFTP_REMOTE_DIR} to {TEMP_DIR}.')
    return local_files


def upload_files_to_gcs(local_files: list):
    storage_client = storage.Client()
    bucket = storage_client.bucket(GCS_BUCKET_NAME)

    for file_path in local_files:
        blob_name = os.path.join(GCS_DESTINATION_DIR, os.path.basename(file_path))
        blob = bucket.blob(blob_name)
        blob.upload_from_filename(file_path)
        print(f'Uploaded file: {file_path} to GCS bucket: {GCS_BUCKET_NAME}')


def main(request):
    try:
        files = download_files_from_sftp()
        upload_files_to_gcs(files)
        cleanup_local_files(files)
        return 'Transfer completed successfully.', 200
    except Exception as e:
        return f'{type(e)}: {e}', 500


if TESTING: main(None)    # for local testing, call the `main(...)` function directly