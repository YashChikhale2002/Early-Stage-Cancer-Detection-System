from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_from_directory, current_app
from flask_login import login_required, current_user
from app.extensions import db
from app.models import User, Report, Appointment
from functools import wraps
from datetime import datetime
import os

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Access denied! Admin privileges required.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_users = User.query.filter_by(is_admin=False).count()
    total_reports = Report.query.count()
    pending_reports = Report.query.filter_by(status='Pending').count()
    urgent_reports = Report.query.filter_by(status='Urgent').count()
    
    recent_reports = Report.query.order_by(Report.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         total_reports=total_reports,
                         pending_reports=pending_reports,
                         urgent_reports=urgent_reports,
                         recent_reports=recent_reports)

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    all_users = User.query.filter_by(is_admin=False).order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users)

@admin_bp.route('/reports')
@login_required
@admin_required
def reports():
    # Get filter parameters
    status_filter = request.args.get('status', 'all')
    risk_filter = request.args.get('risk', 'all')
    
    query = Report.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if risk_filter != 'all':
        query = query.filter_by(risk_level=risk_filter)
    
    all_reports = query.order_by(Report.created_at.desc()).all()
    
    return render_template('admin/reports.html', 
                         reports=all_reports,
                         status_filter=status_filter,
                         risk_filter=risk_filter)

@admin_bp.route('/report/<int:report_id>')
@login_required
@admin_required
def view_report(report_id):
    report = Report.query.get_or_404(report_id)
    return render_template('admin/view_report.html', report=report)

@admin_bp.route('/report/<int:report_id>/update', methods=['POST'])
@login_required
@admin_required
def update_report(report_id):
    report = Report.query.get_or_404(report_id)
    
    status = request.form.get('status')
    risk_level = request.form.get('risk_level')
    notes = request.form.get('notes')
    
    if status:
        report.status = status
    if risk_level:
        report.risk_level = risk_level
    if notes is not None:  # Allow empty notes
        report.notes = notes
    
    report.updated_at = datetime.utcnow()
    
    db.session.commit()
    flash(f'Report #{report_id} updated successfully!', 'success')
    return redirect(url_for('admin.reports'))

@admin_bp.route('/report/<int:report_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_report(report_id):
    report = Report.query.get_or_404(report_id)
    
    # Delete associated file if exists
    if report.report_file:
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as e:
                print(f"Error deleting file: {e}")
    
    db.session.delete(report)
    db.session.commit()
    
    flash(f'Report #{report_id} deleted successfully!', 'success')
    return redirect(url_for('admin.reports'))

@admin_bp.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.is_admin:
        flash('Cannot delete admin user!', 'danger')
        return redirect(url_for('admin.users'))
    
    # Delete all associated files
    for report in user.reports:
        if report.report_file:
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception as e:
                    print(f"Error deleting file: {e}")
    
    username = user.username
    db.session.delete(user)
    db.session.commit()
    
    flash(f'User "{username}" deleted successfully!', 'success')
    return redirect(url_for('admin.users'))

# NEW: Download report file
@admin_bp.route('/report/<int:report_id>/download')
@login_required
@admin_required
def download_report(report_id):
    report = Report.query.get_or_404(report_id)
    
    if not report.report_file:
        flash('No file attached to this report!', 'warning')
        return redirect(url_for('admin.reports'))
    
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
    
    if not os.path.exists(file_path):
        flash('File not found on server!', 'danger')
        return redirect(url_for('admin.reports'))
    
    # Get original filename (remove timestamp prefix)
    original_filename = report.report_file.split('_', 2)[-1] if '_' in report.report_file else report.report_file
    
    return send_from_directory(
        current_app.config['UPLOAD_FOLDER'],
        report.report_file,
        as_attachment=True,
        download_name=f"Report_{report_id}_{original_filename}"
    )

# NEW: View report file inline (for images/PDFs)
@admin_bp.route('/report/<int:report_id>/view-file')
@login_required
@admin_required
def view_report_file(report_id):
    report = Report.query.get_or_404(report_id)
    
    if not report.report_file:
        flash('No file attached to this report!', 'warning')
        return redirect(url_for('admin.reports'))
    
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
    
    if not os.path.exists(file_path):
        flash('File not found on server!', 'danger')
        return redirect(url_for('admin.reports'))
    
    return send_from_directory(
        current_app.config['UPLOAD_FOLDER'],
        report.report_file,
        as_attachment=False  # Display inline in browser
    )

# NEW: Get file info
@admin_bp.route('/report/<int:report_id>/file-info')
@login_required
@admin_required
def file_info(report_id):
    report = Report.query.get_or_404(report_id)
    
    if not report.report_file:
        return jsonify({'error': 'No file attached'}), 404
    
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], report.report_file)
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404
    
    file_size = os.path.getsize(file_path)
    file_ext = os.path.splitext(report.report_file)[1].lower()
    
    # Convert bytes to readable format
    if file_size < 1024:
        size_str = f"{file_size} B"
    elif file_size < 1024 * 1024:
        size_str = f"{file_size / 1024:.2f} KB"
    else:
        size_str = f"{file_size / (1024 * 1024):.2f} MB"
    
    return jsonify({
        'filename': report.report_file,
        'size': size_str,
        'extension': file_ext,
        'can_preview': file_ext in ['.pdf', '.jpg', '.jpeg', '.png']
    })

@admin_bp.route('/stats')
@login_required
@admin_required
def stats():
    # Advanced statistics
    total_users = User.query.filter_by(is_admin=False).count()
    total_reports = Report.query.count()
    
    # Reports by status
    pending = Report.query.filter_by(status='Pending').count()
    reviewed = Report.query.filter_by(status='Reviewed').count()
    urgent = Report.query.filter_by(status='Urgent').count()
    
    # Reports by risk level
    high_risk = Report.query.filter_by(risk_level='High').count()
    medium_risk = Report.query.filter_by(risk_level='Medium').count()
    low_risk = Report.query.filter_by(risk_level='Low').count()
    
    # Cancer types distribution
    from sqlalchemy import func
    cancer_types = db.session.query(
        Report.cancer_type, 
        func.count(Report.id)
    ).group_by(Report.cancer_type).all()
    
    return render_template('admin/stats.html',
                         total_users=total_users,
                         total_reports=total_reports,
                         pending=pending,
                         reviewed=reviewed,
                         urgent=urgent,
                         high_risk=high_risk,
                         medium_risk=medium_risk,
                         low_risk=low_risk,
                         cancer_types=cancer_types)
