pipeline {
    agent any

    options {
        timestamps()
    }

    environment {
        AWS_REGION           = 'ap-south-2'
        LAMBDA_FUNCTION_NAME = 'aa-csv-processing-lambda'
        INPUT_BUCKET         = 'aa-lambda-raw-files-2026'
        OUTPUT_BUCKET        = 'aa-lambda-processed-files-2026'
        ZIP_FILE             = 'function.zip'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install --upgrade pip boto3
                    if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
                '''
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    . .venv/bin/activate
                    python -m unittest discover -v
                '''
            }
        }

        stage('Package Lambda') {
            steps {
                sh '''
                    rm -rf package ${ZIP_FILE}
                    mkdir package
                    cp lambda_function.py package/
                    cd package && zip -r ../${ZIP_FILE} .
                '''
            }
            post {
                success {
                    archiveArtifacts artifacts: "${ZIP_FILE}", fingerprint: true
                }
            }
        }

        stage('Deploy to AWS Lambda') {
            steps {
                sh '''
                    aws lambda update-function-code \
                        --function-name ${LAMBDA_FUNCTION_NAME} \
                        --zip-file fileb://${ZIP_FILE} \
                        --region ${AWS_REGION}

                    aws lambda wait function-updated \
                        --function-name ${LAMBDA_FUNCTION_NAME} \
                        --region ${AWS_REGION}
                '''
            }
        }

        stage('Integration Test') {
            steps {
                sh '''
                    TEST_FILE="jenkins-test-${BUILD_NUMBER}.csv"
                    printf "name,email\nJohn,JOHN@GMAIL.COM\nDavid,david@example.com\n,invalid@gmail.com\n" > ${TEST_FILE}

                    aws s3 cp ${TEST_FILE} s3://${INPUT_BUCKET}/uploads/${TEST_FILE} --region ${AWS_REGION}

                    OUTPUT_KEY="processed/uploads/${TEST_FILE}"
                    for i in $(seq 1 30); do
                        if aws s3api head-object --bucket ${OUTPUT_BUCKET} --key "${OUTPUT_KEY}" --region ${AWS_REGION} >/dev/null 2>&1; then
                            break
                        fi
                        sleep 5
                    done

                    aws s3 cp s3://${OUTPUT_BUCKET}/${OUTPUT_KEY} processed-output.csv --region ${AWS_REGION}
                    grep -q "John,john@gmail.com" processed-output.csv
                    grep -q "David,david@example.com" processed-output.csv
                    ! grep -q "invalid@gmail.com" processed-output.csv
                '''
            }
        }
    }

    post {
        success {
            echo 'Pipeline succeeded: Lambda deployed and verified.'
        }
        failure {
            echo 'Pipeline failed: check Console Output.'
        }
    }
}
