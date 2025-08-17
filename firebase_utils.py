import firebase_admin
from firebase_admin import credentials, firestore
import streamlit as st
import hashlib
import uuid
from datetime import datetime, date
import warnings

# Suppress Firestore query warnings
warnings.filterwarnings("ignore", message="Detected filter using positional arguments")

def initialize_firebase():
    """Initialize Firebase Admin SDK with Streamlit secrets"""
    if not firebase_admin._apps:
        try:
            cred_dict = {
                "type": st.secrets["firebase"]["type"],
                "project_id": st.secrets["firebase"]["project_id"],
                "private_key_id": st.secrets["firebase"]["private_key_id"],
                "private_key": st.secrets["firebase"]["private_key"].replace('\\n', '\n'),
                "client_email": st.secrets["firebase"]["client_email"],
                "client_id": st.secrets["firebase"]["client_id"],
                "auth_uri": st.secrets["firebase"]["auth_uri"],
                "token_uri": st.secrets["firebase"]["token_uri"],
                "auth_provider_x509_cert_url": st.secrets["firebase"]["auth_provider_x509_cert_url"],
                "client_x509_cert_url": st.secrets["firebase"]["client_x509_cert_url"]
            }
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
        except Exception as e:
            st.error(f"Failed to initialize Firebase: {str(e)}")
            raise
    return firestore.client()

db = initialize_firebase()

def hash_password(password):
    """Hash a password with a unique salt"""
    salt = uuid.uuid4().hex
    return hashlib.sha256(salt.encode() + password.encode()).hexdigest() + ':' + salt

def check_password(hashed_password, user_password):
    """Check if the provided password matches the stored hashed password"""
    password, salt = hashed_password.split(':')
    return password == hashlib.sha256(salt.encode() + user_password.encode()).hexdigest()

def create_user(username, password):
    """Create a new user in Firestore"""
    try:
        users_ref = db.collection('users')
        query = users_ref.where('username', '==', username).limit(1)
        docs = query.get()
        
        if len(docs) > 0:
            return False  # User already exists
        
        hashed_pw = hash_password(password)
        user_data = {
            'username': username,
            'password': hashed_pw,
            'created_at': firestore.SERVER_TIMESTAMP
        }
        users_ref.add(user_data)
        return True
    except Exception as e:
        st.error(f"Error creating user: {str(e)}")
        return False

def authenticate_user(username, password):
    """Authenticate a user"""
    try:
        users_ref = db.collection('users')
        query = users_ref.where('username', '==', username).limit(1)
        docs = query.get()
        
        if len(docs) == 0:
            return False, None
        
        user_data = docs[0].to_dict()
        if check_password(user_data['password'], password):
            return True, docs[0].id  # Return user_id
        return False, None
    except Exception as e:
        st.error(f"Authentication error: {str(e)}")
        return False, None

def get_user_data(user_id):
    """Get user data from Firestore"""
    try:
        users_ref = db.collection('users')
        doc = users_ref.document(user_id).get()
        return doc.to_dict() if doc.exists else None
    except Exception as e:
        st.error(f"Error fetching user data: {str(e)}")
        return None

def add_transaction(user_id, transaction_type, data):
    """Add an income or expense transaction"""
    try:
        collection = 'incomes' if transaction_type == 'income' else 'expenses'
        
        # Convert date to datetime if needed
        if 'date' in data and isinstance(data['date'], date):
            data['date'] = datetime.combine(data['date'], datetime.min.time())
        
        data['user_id'] = user_id
        data['timestamp'] = firestore.SERVER_TIMESTAMP
        _, doc_ref = db.collection(collection).add(data)
        return doc_ref.id
    except Exception as e:
        st.error(f"Error adding transaction: {str(e)}")
        return None

def get_transactions(user_id, transaction_type, start_date=None, end_date=None):
    """Get all transactions with proper index support"""
    try:
        collection = 'incomes' if transaction_type == 'income' else 'expenses'
        
        # Base query with required index fields first
        query = db.collection(collection).where('user_id', '==', user_id)
        
        # Apply date range if provided
        if start_date and end_date:
            start_datetime = datetime.combine(start_date, datetime.min.time())
            end_datetime = datetime.combine(end_date, datetime.max.time())
            query = query.where('date', '>=', start_datetime) \
                         .where('date', '<=', end_datetime)
        
        # Apply sorting (must match index)
        query = query.order_by('date', direction=firestore.Query.DESCENDING)
        
        docs = query.get()
        return [doc.to_dict() for doc in docs]
    except Exception as e:
        st.error(f"Error fetching transactions: {str(e)}")
        if "index" in str(e).lower():
            st.error("Please create the required Firestore index for transactions")
        return []

def set_budget(user_id, month, year, category, amount):
    """Set or update a monthly budget"""
    try:
        budgets_ref = db.collection('budgets')
        query = budgets_ref.where('user_id', '==', user_id)\
                          .where('month', '==', month)\
                          .where('year', '==', year)\
                          .where('category', '==', category).limit(1)
        docs = query.get()
        
        if len(docs) > 0:
            # Update existing budget
            budgets_ref.document(docs[0].id).update({'amount': amount})
            return docs[0].id
        else:
            # Create new budget
            budget_data = {
                'user_id': user_id,
                'month': month,
                'year': year,
                'category': category,
                'amount': amount,
                'created_at': firestore.SERVER_TIMESTAMP
            }
            _, doc_ref = budgets_ref.add(budget_data)
            return doc_ref.id
    except Exception as e:
        st.error(f"Error setting budget: {str(e)}")
        return None

def get_budgets(user_id, month=None, year=None):
    """Get all budgets for a user with proper index support"""
    try:
        query = db.collection('budgets').where('user_id', '==', user_id)
        
        if month and year:
            # Apply filters in index order
            query = query.where('month', '==', month)\
                         .where('year', '==', year)
        
        # Apply sorting (must match index)
        query = query.order_by('created_at', direction=firestore.Query.DESCENDING)
        
        docs = query.get()
        return [doc.to_dict() for doc in docs]
    except Exception as e:
        st.error(f"Error fetching budgets: {str(e)}")
        if "index" in str(e).lower():
            st.error("Please create the required Firestore index for budgets")
        return []

def get_budget_categories(user_id):
    """Get all unique budget categories for a user"""
    try:
        budgets = get_budgets(user_id)
        return list(set(budget['category'] for budget in budgets if 'category' in budget))
    except Exception as e:
        st.error(f"Error fetching budget categories: {str(e)}")
        return []