
import json
import os
import logging
import boto3
from botocore.exceptions import ClientError

# --------------------------------------------------
# Configuration from Lambda Environment Variables
# --------------------------------------------------

SERVICE_NAME = os.environ.get("SERVICE_NAME", "employee-service")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "dev")
SECRET_NAME = os.environ.get("SECRET_NAME", "employee-service/api-key")
AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

# --------------------------------------------------
# Logging
# --------------------------------------------------

logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)

# --------------------------------------------------
# AWS Secrets Manager Client
# --------------------------------------------------

secrets_client = boto3.client(
    "secretsmanager",
    region_name=AWS_REGION
)

# Cache secret between warm Lambda invocations
_cached_api_key = None


# --------------------------------------------------
# Sample Employee Data
# --------------------------------------------------

EMPLOYEES = [
    {
        "id": "EMP001",
        "name": "Aarav Sharma",
        "department": "Engineering",
        "role": "DevOps Engineer",
        "status": "Active"
    },
    {
        "id": "EMP002",
        "name": "Priya Mehta",
        "department": "IT",
        "role": "Systems Engineer",
        "status": "Active"
    },
    {
        "id": "EMP003",
        "name": "Rahul Patil",
        "department": "Security",
        "role": "Security Analyst",
        "status": "Active"
    }
]


# --------------------------------------------------
# Retrieve API Key from AWS Secrets Manager
# --------------------------------------------------

def get_api_key():

    global _cached_api_key

    if _cached_api_key:
        return _cached_api_key

    try:
        response = secrets_client.get_secret_value(
            SecretId=SECRET_NAME
        )

        secret_data = json.loads(response["SecretString"])

        _cached_api_key = secret_data["api_key"]

        return _cached_api_key

    except (ClientError, KeyError, json.JSONDecodeError):
        logger.exception("Unable to retrieve API secret")
        raise RuntimeError("Secret retrieval failed")


# --------------------------------------------------
# API Key Authentication
# --------------------------------------------------

def authenticate(event):

    headers = event.get("headers") or {}

    provided_key = (
        headers.get("x-api-key")
        or headers.get("X-API-Key")
    )

    if not provided_key:
        return False

    expected_key = get_api_key()

    return provided_key == expected_key


# --------------------------------------------------
# Standard API Response
# --------------------------------------------------

def create_response(status_code, body):

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store"
        },
        "body": json.dumps(body)
    }


# --------------------------------------------------
# Health Check
# --------------------------------------------------

def health_check():

    return create_response(
        200,
        {
            "service": SERVICE_NAME,
            "environment": ENVIRONMENT,
            "status": "healthy"
        }
    )


# --------------------------------------------------
# Get All Employees
# --------------------------------------------------

def get_employees():

    return create_response(
        200,
        {
            "message": "Employees retrieved successfully",
            "count": len(EMPLOYEES),
            "employees": EMPLOYEES
        }
    )


# --------------------------------------------------
# Get Employee By ID
# --------------------------------------------------

def get_employee_by_id(employee_id):

    for employee in EMPLOYEES:

        if employee["id"] == employee_id:

            return create_response(
                200,
                {
                    "message": "Employee found",
                    "employee": employee
                }
            )

    return create_response(
        404,
        {
            "message": "Employee not found"
        }
    )


# --------------------------------------------------
# Create Employee (Demo Endpoint)
# --------------------------------------------------

def create_employee(event):

    try:

        body = json.loads(event.get("body") or "{}")

        name = body.get("name")
        department = body.get("department")
        role = body.get("role")

        if not name or not department or not role:

            return create_response(
                400,
                {
                    "message": "Name, department and role are required"
                }
            )

        # Demo only: does not persist employee records.
        # A database would be added for real storage.

        new_employee = {
            "id": "EMP004",
            "name": name,
            "department": department,
            "role": role,
            "status": "Active"
        }

        logger.info("Employee creation request validated")

        return create_response(
            201,
            {
                "message": "Employee request accepted",
                "employee": new_employee
            }
        )

    except json.JSONDecodeError:

        return create_response(
            400,
            {
                "message": "Invalid JSON request body"
            }
        )


# --------------------------------------------------
# Main Lambda Handler
# --------------------------------------------------

def lambda_handler(event, context):

    logger.info(
        "Request received",
        extra={
            "request_id": context.aws_request_id,
            "environment": ENVIRONMENT
        }
    )

    method = event.get("httpMethod", "GET")

    path = event.get("path", "/")

    # Health check does not require API key
    if path == "/health":

        return health_check()

    # Authenticate all other endpoints
    try:

        if not authenticate(event):

            return create_response(
                401,
                {
                    "message": "Unauthorized"
                }
            )

    except RuntimeError:

        return create_response(
            500,
            {
                "message": "Authentication service unavailable"
            }
        )

    # GET /employees
    if method == "GET" and path == "/employees":

        return get_employees()

    # GET /employees/EMP001
    if method == "GET" and path.startswith("/employees/"):

        employee_id = path.split("/")[-1]

        return get_employee_by_id(employee_id)

    # POST /employees
    if method == "POST" and path == "/employees":

        return create_employee(event)

    return create_response(
        404,
        {
            "message": "Route not found"
        }
    )
