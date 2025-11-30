from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, send_from_directory, jsonify
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Report, Appointment, AIPrediction  # Add AIPrediction
from werkzeug.utils import secure_filename
import os
from datetime import datetime
from app.ai_model import predictor  # Import AI predictor

user_bp = Blueprint('user', __name__)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

@user_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for('admin.dashboard'))
    
    total_reports = Report.query.filter_by(user_id=current_user.id).count()
    pending_reports = Report.query.filter_by(user_id=current_user.id, status='Pending').count()
    recent_reports = Report.query.filter_by(user_id=current_user.id)\
                          .order_by(Report.created_at.desc()).limit(3).all()
    upcoming_appointments = Appointment.query.filter_by(user_id=current_user.id, status='Scheduled')\
                                     .order_by(Appointment.appointment_date).limit(3).all()
    
    return render_template('user/dashboard.html',
                         total_reports=total_reports,
                         pending_reports=pending_reports,
                         recent_reports=recent_reports,
                         appointments=upcoming_appointments)

@user_bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        cancer_type = request.form.get('cancer_type')
        symptoms = request.form.get('symptoms')
        file = request.files.get('report_file')
        
        if not cancer_type:
            flash('Please select cancer type!', 'danger')
            return redirect(url_for('user.upload'))
        
        filename = None
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filename = f"{current_user.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
        
        new_report = Report(
            user_id=current_user.id,
            cancer_type=cancer_type,
            symptoms=symptoms,
            report_file=filename,
            risk_level='Medium',
            status='Pending'
        )
        
        db.session.add(new_report)
        db.session.commit()
        
        flash('Report submitted successfully!', 'success')
        return redirect(url_for('user.history'))
    
    return render_template('user/upload.html')

@user_bp.route('/history')
@login_required
def history():
    reports = Report.query.filter_by(user_id=current_user.id)\
                   .order_by(Report.created_at.desc()).all()
    return render_template('user/history.html', reports=reports)

@user_bp.route('/report/<int:report_id>/download')
@login_required
def download_my_report(report_id):
    report = Report.query.get_or_404(report_id)
    
    if report.user_id != current_user.id:
        flash('Access denied!', 'danger')
        return redirect(url_for('user.history'))
    
    if not report.report_file:
        flash('No file attached to this report!', 'warning')
        return redirect(url_for('user.history'))
    
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
    if not os.path.exists(file_path):
        flash('File not found on server!', 'danger')
        return redirect(url_for('user.history'))
    
    original_filename = report.report_file.split('_', 2)[-1] if '_' in report.report_file else report.report_file
    
    return send_from_directory(
        current_app.config['UPLOAD_FOLDER'],
        report.report_file,
        as_attachment=True,
        download_name=f"MyReport_{report_id}_{original_filename}"
    )

# NEW: AI Prediction Routes
@user_bp.route('/ai-predict', methods=['GET', 'POST'])
@login_required
def ai_predict():
    """AI-based cancer risk prediction"""
    if request.method == 'POST':
        # Collect form data
        patient_data = {
            'age': request.form.get('age'),
            'gender': request.form.get('gender'),
            'cancer_type': request.form.get('cancer_type'),
            'smoking': request.form.get('smoking'),
            'alcohol': request.form.get('alcohol'),
            'family_history': request.form.get('family_history'),
            'bmi': request.form.get('bmi'),
            'exercise_frequency': request.form.get('exercise_frequency'),
            'chronic_disease': request.form.get('chronic_disease'),
            'stress_level': request.form.get('stress_level'),
            'sleep_hours': request.form.get('sleep_hours'),
            'previous_cancer': request.form.get('previous_cancer')
        }
        
        # Get AI prediction
        try:
            prediction_result = predictor.predict_cancer_risk(patient_data)
            
            # Save prediction to database
            new_prediction = AIPrediction(
                user_id=current_user.id,
                cancer_type=patient_data['cancer_type'],
                age=int(patient_data['age']),
                gender=patient_data['gender'],
                smoking=patient_data['smoking'],
                alcohol=patient_data['alcohol'],
                family_history=patient_data['family_history'],
                bmi=float(patient_data['bmi']),
                exercise_frequency=int(patient_data['exercise_frequency']),
                chronic_disease=patient_data['chronic_disease'],
                stress_level=int(patient_data['stress_level']),
                sleep_hours=int(patient_data['sleep_hours']),
                previous_cancer=patient_data['previous_cancer'],
                predicted_risk=prediction_result['risk_level'],
                confidence_score=prediction_result['confidence'],
                recommendations='\n'.join(prediction_result['recommendations'])
            )
            
            db.session.add(new_prediction)
            db.session.commit()
            
            flash('AI prediction completed successfully!', 'success')
            return render_template('user/prediction_result.html', 
                                 prediction=prediction_result,
                                 patient_data=patient_data)
        
        except Exception as e:
            flash(f'Prediction error: {str(e)}', 'danger')
            return redirect(url_for('user.ai_predict'))
    
    return render_template('user/ai_predict.html')

@user_bp.route('/ai-predictions')
@login_required
def ai_predictions():
    """View all AI prediction history"""
    predictions = AIPrediction.query.filter_by(user_id=current_user.id)\
                               .order_by(AIPrediction.created_at.desc()).all()
    return render_template('user/ai_predictions.html', predictions=predictions)
