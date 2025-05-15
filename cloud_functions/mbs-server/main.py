"""
MBS AI Pricing Engine Function
Author: Gil Shulman
Date: 2025-04-14
"""

import functions_framework
import os
import json
import logging
from datetime import datetime, timedelta
import firebase_admin
from firebase_admin import auth, credentials
from flask import Request, jsonify, make_response
from pricing import calculate_price

# os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = '/Users/gil/git/ficc/creds.json'

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Firebase Admin SDK
try:
    if os.environ.get("ENVIRONMENT") == "production":
        firebase_admin.initialize_app()
    else:
        cred = credentials.Certificate("fbAdminConfig.json")
        firebase_admin.initialize_app(cred)
    logger.info("Firebase initialized successfully")
except ValueError:
    # App already initialized
    logger.info("Firebase app already initialized")
    pass

# Simple in-memory token cache
token_cache = {}

def verify_token(token):
    """
    Verifies a Firebase ID token and caches it
    
    Returns:
        str: Authenticated user's email
    Raises:
        Exception: If token is invalid
    """
    current_time = datetime.now()
    if token in token_cache:
        email, timestamp = token_cache[token]
        if current_time - timestamp <= timedelta(minutes=30):
            logger.info(f"Using cached token for {email}")
            return email

    try:
        decoded_token = auth.verify_id_token(token)
        email = decoded_token.get('email', '')
        token_cache[token] = (email, current_time)
        logger.info(f"Verified token for {email}")
        return email
    except Exception as e:
        logger.error(f"Token verification failed: {str(e)}")
        raise Exception(f"Invalid token: {str(e)}")

@functions_framework.http
def main(request: Request):
    """
    Main entry point for the MBS AI Pricing Engine Function.
    Handles CORS and authentication before processing pricing requests.
    """
    # Handle CORS preflight request
    if request.method == "OPTIONS":
        # Echo requested method & headers
        allow_headers = request.headers.get(
            "Access-Control-Request-Headers", 
            "Content-Type, Authorization"
        )
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
            "Access-Control-Allow-Headers": allow_headers,
            "Access-Control-Max-Age": "3600",
        }
        return ("", 204, headers)

    # Standard response headers for all other requests
    headers = {"Access-Control-Allow-Origin": "*"}

    try:
        # Handle health check
        if request.method == 'GET':
            logger.info("Received health check request")
            return make_response(jsonify({
                "status": "ok", 
                "message": "MBS AI Pricing Engine Function is running"
            }), 200, headers)

        # Parse request data
        data = request.get_json(silent=True)
        if not data:
            logger.error("Invalid JSON in request")
            return make_response(jsonify({
                "error": "Invalid JSON in request body"
            }), 400, headers)

        # Extract parameters
        cusip = data.get("cusip", "").upper()
        amount = data.get("amount", 0)
        trade_type = data.get("trade_type", "")
        reporting_party_type = data.get("reporting_party_type", "")  # D/T
        reporting_party_side = data.get("reporting_party_side", "")  # 1/0
        token = data.get("token", "")
        
        # For backward compatibility
        counterparty_type = trade_type
        
        logger.info(f"Pricing request for CUSIP {cusip}, amount: {amount}, " 
                   f"reporting_party_type: {reporting_party_type}, "
                   f"counterparty_type: {counterparty_type}, "
                   f"reporting_party_side: {reporting_party_side}")

        # Verify authentication
        if not token:
            logger.error("Missing authentication token")
            return make_response(jsonify({
                "error": "Missing authentication token"
            }), 401, headers)

        email = verify_token(token)
        logger.info(f"Authenticated request from {email}")

        # Calculate price using our pricing engine
        pricing_result = calculate_price(
            cusip=cusip,
            amount=amount,
            reporting_party_type=reporting_party_type,
            counterparty_type=counterparty_type,
            reporting_party_side=reporting_party_side
        )
        
        # Return pricing response with CORS headers
        return make_response(jsonify(pricing_result), 200, headers)
        
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return make_response(jsonify({
            "error": str(e)
        }), 500, headers)