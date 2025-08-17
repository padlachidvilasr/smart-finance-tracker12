import streamlit as st
from firebase_utils import *
from finance_utils import *
from datetime import datetime, date
import pandas as pd
import plotly.express as px
from dateutil.relativedelta import relativedelta

# Page configuration
st.set_page_config(
    page_title="Smart Finance Tracker",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main {
        max-width: 1200px;
        padding: 2rem;
    }
    .sidebar .sidebar-content {
        padding: 1rem;
    }
    .stButton>button {
        width: 100%;
    }
    .stAlert {
        padding: 1rem;
    }
    .stDataFrame {
        width: 100%;
    }
    .metric-card {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    </style>
""", unsafe_allow_html=True)

# Session state initialization
if 'user_id' not in st.session_state:
    st.session_state.user_id = None
if 'page' not in st.session_state:
    st.session_state.page = 'login'

# Authentication functions
def show_login_page():
    st.title("Smart Finance Tracker")
    st.subheader("Login to your account")
    
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        login_button = st.form_submit_button("Login")
        
        if login_button:
            authenticated, user_id = authenticate_user(username, password)
            if authenticated:
                st.session_state.user_id = user_id
                st.session_state.page = 'dashboard'
                st.rerun()
            else:
                st.error("Invalid username or password")
    
    st.markdown("Don't have an account?")
    if st.button("Sign Up"):
        st.session_state.page = 'signup'
        st.rerun()

def show_signup_page():
    st.title("Create New Account")
    
    with st.form("signup_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")
        signup_button = st.form_submit_button("Sign Up")
        
        if signup_button:
            if password != confirm_password:
                st.error("Passwords do not match")
            else:
                success = create_user(username, password)
                if success:
                    st.success("Account created successfully! Please login.")
                    st.session_state.page = 'login'
                    st.rerun()
                else:
                    st.error("Username already exists")

# Main application pages
def show_dashboard():
    st.sidebar.title("Navigation")
    page_options = {
        "Dashboard": "dashboard",
        "Add Income": "add_income",
        "Add Expense": "add_expense",
        "Set Budget": "set_budget",
        "View Transactions": "view_transactions",
        "Reports": "reports"
    }
    
    selected_page = st.sidebar.radio("Go to", list(page_options.keys()))
    st.session_state.page = page_options[selected_page]
    
    if st.sidebar.button("Logout"):
        st.session_state.user_id = None
        st.session_state.page = 'login'
        st.rerun()
    
    # Display current month and year in sidebar
    now = datetime.now()
    current_month = now.month
    current_year = now.year
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("Quick Stats")
    
    # Get transactions for current month
    start_date = date(current_year, current_month, 1)
    end_date = (start_date + relativedelta(months=1)) - relativedelta(days=1)
    
    incomes = get_transactions(st.session_state.user_id, 'income', start_date, end_date)
    expenses = get_transactions(st.session_state.user_id, 'expense', start_date, end_date)
    
    total_income = sum(income['amount'] for income in incomes)
    total_expense = sum(expense['amount'] for expense in expenses)
    savings = total_income - total_expense
    
    st.sidebar.markdown(f"""
        <div class="metric-card">
            <h4>Current Month</h4>
            <p>Income: ${total_income:,.2f}</p>
            <p>Expenses: ${total_expense:,.2f}</p>
            <p>Savings: ${savings:,.2f}</p>
        </div>
    """, unsafe_allow_html=True)
    
    # Budget alerts
    budgets = get_budgets(st.session_state.user_id, current_month, current_year)
    if budgets:
        expense_df = transactions_to_dataframe(expenses)
        if not expense_df.empty:
            expense_df['date'] = pd.to_datetime(expense_df['date'])
            expense_df['month'] = expense_df['date'].dt.month
            expense_df['year'] = expense_df['date'].dt.year
            
            actual_spending = expense_df.groupby(['year', 'month', 'category'])['amount'].sum().reset_index()
            
            for budget in budgets:
                category = budget['category']
                budget_amount = budget['amount']
                actual_amount = actual_spending[
                    (actual_spending['category'] == category) & 
                    (actual_spending['month'] == current_month) & 
                    (actual_spending['year'] == current_year)
                ]['amount'].sum()
                
                if actual_amount > budget_amount:
                    st.sidebar.warning(f"Budget exceeded for {category}: ${actual_amount:,.2f} / ${budget_amount:,.2f}")

def render_dashboard():
    st.title("Dashboard")
    
    # Date range selector
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=date.today() - relativedelta(months=3))
    with col2:
        end_date = st.date_input("End Date", value=date.today())
    
    # Get data
    incomes = get_transactions(st.session_state.user_id, 'income', start_date, end_date)
    expenses = get_transactions(st.session_state.user_id, 'expense', start_date, end_date)
    
    if not incomes and not expenses:
        st.info("No transactions found for the selected period")
        return
    
    # Summary metrics
    total_income = sum(income['amount'] for income in incomes) if incomes else 0
    total_expense = sum(expense['amount'] for expense in expenses) if expenses else 0
    savings = total_income - total_expense
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Income", f"${total_income:,.2f}")
    col2.metric("Total Expenses", f"${total_expense:,.2f}")
    col3.metric("Net Savings", f"${savings:,.2f}")
    
    st.markdown("---")
    
    # Monthly trends
    st.subheader("Monthly Trends")
    monthly_totals = calculate_monthly_totals(incomes, expenses)
    if not monthly_totals.empty:
        fig = plot_monthly_trends(monthly_totals)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data available for monthly trends")
    
    # Spending by category
    if expenses:
        st.subheader("Spending by Category")
        expense_df = transactions_to_dataframe(expenses)
        fig = plot_category_spending(expense_df)
        st.plotly_chart(fig, use_container_width=True)
    
    # Budget vs Actual
    budgets = get_budgets(st.session_state.user_id)
    if budgets and expenses:
        st.subheader("Budget vs Actual Spending")
        comparison_df = calculate_budget_vs_actual(expenses, budgets)
        if not comparison_df.empty:
            fig = plot_budget_vs_actual(comparison_df)
            st.plotly_chart(fig, use_container_width=True)
            
            # Show budget status table
            st.write("Budget Status:")
            display_df = comparison_df[['month', 'year', 'category', 'amount_budget', 'amount_actual', 'difference']]
            display_df.columns = ['Month', 'Year', 'Category', 'Budget', 'Actual', 'Remaining']
            st.dataframe(display_df.style.format({
                'Budget': '${:,.2f}',
                'Actual': '${:,.2f}',
                'Remaining': '${:,.2f}'
            }))
        else:
            st.info("No budget data available for comparison with actual spending")

def render_add_income():
    st.title("Add Income")
    
    with st.form("add_income_form"):
        source = st.text_input("Income Source*", placeholder="Salary, Freelance, etc.")
        amount = st.number_input("Amount*", min_value=0.01, step=0.01, format="%.2f")
        date = st.date_input("Date*", value=datetime.today())
        notes = st.text_area("Notes")
        submit_button = st.form_submit_button("Add Income")
        
        if submit_button:
            if not source or not amount:
                st.error("Please fill all required fields (*)")
            else:
                income_data = {
                    'source': source,
                    'amount': float(amount),
                    'date': date,
                    'notes': notes
                }
                add_transaction(st.session_state.user_id, 'income', income_data)
                st.success("Income added successfully!")

def render_add_expense():
    st.title("Add Expense")
    
    # Common expense categories
    categories = [
        "Housing", "Utilities", "Food", "Transportation", "Healthcare",
        "Entertainment", "Education", "Shopping", "Personal Care", "Debt Payments",
        "Savings", "Investments", "Gifts", "Donations", "Other"
    ]
    
    with st.form("add_expense_form"):
        category = st.selectbox("Category*", categories)
        amount = st.number_input("Amount*", min_value=0.01, step=0.01, format="%.2f")
        date = st.date_input("Date*", value=datetime.today())
        description = st.text_area("Description")
        submit_button = st.form_submit_button("Add Expense")
        
        if submit_button:
            if not category or not amount:
                st.error("Please fill all required fields (*)")
            else:
                expense_data = {
                    'category': category,
                    'amount': float(amount),
                    'date': date,
                    'description': description
                }
                add_transaction(st.session_state.user_id, 'expense', expense_data)
                st.success("Expense added successfully!")

def render_set_budget():
    st.title("Set Monthly Budget")
    
    now = datetime.now()
    current_year = now.year
    years = [current_year - 1, current_year, current_year + 1]
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    
    with st.form("set_budget_form"):
        col1, col2 = st.columns(2)
        with col1:
            month = st.selectbox("Month*", months, index=now.month - 1)
        with col2:
            year = st.selectbox("Year*", years, index=1)
        
        category = st.selectbox(
            "Category*",
            ["ALL"] + get_budget_categories(st.session_state.user_id),
            help="Select 'ALL' for a total monthly budget"
        )
        
        amount = st.number_input(
            "Budget Amount*", 
            min_value=0.01, 
            step=1.0, 
            format="%.2f",
            help="Enter the maximum amount you want to spend for this category in the selected month"
        )
        
        submit_button = st.form_submit_button("Set Budget")
        
        if submit_button:
            if not month or not year or not category or not amount:
                st.error("Please fill all required fields (*)")
            else:
                month_num = months.index(month) + 1
                set_budget(st.session_state.user_id, month_num, year, category, float(amount))
                st.success(f"Budget set for {month} {year}: ${amount:,.2f} for {category}")

def render_view_transactions():
    st.title("View Transactions")
    
    # Date range selector
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=date.today() - relativedelta(months=1))
    with col2:
        end_date = st.date_input("End Date", value=date.today())
    
    # Transaction type selector
    transaction_type = st.radio("Transaction Type", ["All", "Income", "Expense"])
    
    # Get data based on filters
    incomes = []
    expenses = []
    
    if transaction_type in ["All", "Income"]:
        incomes = get_transactions(st.session_state.user_id, 'income', start_date, end_date)
    if transaction_type in ["All", "Expense"]:
        expenses = get_transactions(st.session_state.user_id, 'expense', start_date, end_date)
    
    # Display transactions
    if transaction_type == "All":
        st.subheader("Income Transactions")
        if incomes:
            income_df = transactions_to_dataframe(incomes)
            st.dataframe(income_df)
        else:
            st.info("No income transactions found for the selected period")
        
        st.subheader("Expense Transactions")
        if expenses:
            expense_df = transactions_to_dataframe(expenses)
            st.dataframe(expense_df)
        else:
            st.info("No expense transactions found for the selected period")
    elif transaction_type == "Income":
        if incomes:
            income_df = transactions_to_dataframe(incomes)
            st.dataframe(income_df)
        else:
            st.info("No income transactions found for the selected period")
    else:  # Expense
        if expenses:
            expense_df = transactions_to_dataframe(expenses)
            st.dataframe(expense_df)
        else:
            st.info("No expense transactions found for the selected period")
    
    # Export to CSV
    if incomes or expenses:
        st.markdown("---")
        st.subheader("Export Data")
        
        if st.button("Export to CSV"):
            if transaction_type == "All":
                income_df = transactions_to_dataframe(incomes)
                expense_df = transactions_to_dataframe(expenses)
                income_df['type'] = 'income'
                expense_df['type'] = 'expense'
                combined_df = pd.concat([income_df, expense_df])
                csv = combined_df.to_csv(index=False)
            elif transaction_type == "Income":
                csv = transactions_to_dataframe(incomes).to_csv(index=False)
            else:
                csv = transactions_to_dataframe(expenses).to_csv(index=False)
            
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"transactions_{start_date}_to_{end_date}.csv",
                mime="text/csv"
            )

def render_reports():
    st.title("Financial Reports")
    
    # Date range selector
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=date.today() - relativedelta(months=6))
    with col2:
        end_date = st.date_input("End Date", value=date.today())
    
    # Get data
    incomes = get_transactions(st.session_state.user_id, 'income', start_date, end_date)
    expenses = get_transactions(st.session_state.user_id, 'expense', start_date, end_date)
    
    if not incomes and not expenses:
        st.info("No transactions found for the selected period")
        return
    
    # Spending by category report
    if expenses:
        st.subheader("Spending by Category")
        expense_df = transactions_to_dataframe(expenses)
        category_summary = calculate_summary(expense_df)
        st.dataframe(category_summary.style.format('${:,.2f}'))
        
        # Monthly spending by category
        st.subheader("Monthly Spending by Category")
        expense_df['month_year'] = expense_df['date'].dt.to_period('M').astype(str)
        pivot_df = expense_df.pivot_table(
            index='month_year',
            columns='category',
            values='amount',
            aggfunc='sum',
            fill_value=0
        )
        st.dataframe(pivot_df.style.format('${:,.2f}'))
    
    # Income sources report
    if incomes:
        st.subheader("Income Sources")
        income_df = transactions_to_dataframe(incomes)
        source_summary = calculate_summary(income_df, 'source')
        st.dataframe(source_summary.style.format('${:,.2f}'))

# Main app router
def main():
    if st.session_state.page == 'login':
        show_login_page()
    elif st.session_state.page == 'signup':
        show_signup_page()
    else:
        show_dashboard()
        
        if st.session_state.page == 'dashboard':
            render_dashboard()
        elif st.session_state.page == 'add_income':
            render_add_income()
        elif st.session_state.page == 'add_expense':
            render_add_expense()
        elif st.session_state.page == 'set_budget':
            render_set_budget()
        elif st.session_state.page == 'view_transactions':
            render_view_transactions()
        elif st.session_state.page == 'reports':
            render_reports()

if __name__ == "__main__":
    main()