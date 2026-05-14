pipeline {
    agent any

    triggers {
        cron('H 2 * * *')
    }

    parameters {
        booleanParam(
            name: 'RUN_DAILY_EXTRACT',
            defaultValue: false,
            description: 'Run yesterday DB extraction after validation. Enable this only on the scheduled production job.'
        )
    }

    environment {
        PYTHONDONTWRITEBYTECODE = '1'
        PIP_DISABLE_PIP_VERSION_CHECK = '1'
    }

    stages {
        stage('Install') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'python -m pip install --upgrade pip'
                        sh 'python -m pip install -e ".[dev]"'
                    } else {
                        bat 'python -m pip install --upgrade pip'
                        bat 'python -m pip install -e ".[dev]"'
                    }
                }
            }
        }

        stage('Test') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'python -m pytest -q'
                        sh 'python -m team_performance.cli inspect'
                    } else {
                        bat 'python -m pytest -q'
                        bat 'python -m team_performance.cli inspect'
                    }
                }
            }
        }

        stage('Package Check') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'python -m compileall -q src'
                    } else {
                        bat 'python -m compileall -q src'
                    }
                }
            }
        }

        stage('Daily DB Extract') {
            when {
                anyOf {
                    triggeredBy 'TimerTrigger'
                    expression { return params.RUN_DAILY_EXTRACT }
                }
            }
            steps {
                script {
                    if (isUnix()) {
                        sh 'python -m team_performance.cli extract-yesterday'
                    } else {
                        bat 'python -m team_performance.cli extract-yesterday'
                    }
                }
            }
        }
    }
}
