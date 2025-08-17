import pandas as pd
import plotly.express as px
from datetime import datetime
import warnings

def transactions_to_dataframe(transactions):
    """Convert a list of transactions to a pandas DataFrame with proper datetime handling"""
    if not transactions:
        return pd.DataFrame()
    
    df = pd.DataFrame(transactions)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        # Convert to naive datetime if timezone-aware
        if df['date'].dt.tz is not None:
            df['date'] = df['date'].dt.tz_convert(None)
    return df

def calculate_summary(df, group_by='category'):
    """Calculate summary statistics for transactions with proper grouping"""
    if df.empty:
        return pd.DataFrame()
    
    summary = df.groupby(group_by)['amount'].agg(['sum', 'count', 'mean'])
    summary.columns = ['Total Amount', 'Transaction Count', 'Average Amount']
    return summary.sort_values('Total Amount', ascending=False)

def calculate_monthly_totals(incomes, expenses):
    """Calculate monthly totals with proper timezone handling"""
    income_df = transactions_to_dataframe(incomes)
    expense_df = transactions_to_dataframe(expenses)
    
    if income_df.empty and expense_df.empty:
        return pd.DataFrame()
    
    monthly_data = []
    
    if not income_df.empty:
        income_df['month_year'] = income_df['date'].dt.to_period('M')
        monthly_income = income_df.groupby('month_year')['amount'].sum().reset_index()
        monthly_income.columns = ['month_year', 'income']
        monthly_data.append(monthly_income)
    
    if not expense_df.empty:
        expense_df['month_year'] = expense_df['date'].dt.to_period('M')
        monthly_expense = expense_df.groupby('month_year')['amount'].sum().reset_index()
        monthly_expense.columns = ['month_year', 'expense']
        monthly_data.append(monthly_expense)
    
    if len(monthly_data) == 2:
        monthly_totals = pd.merge(monthly_data[0], monthly_data[1], on='month_year', how='outer')
    else:
        monthly_totals = monthly_data[0]
    
    monthly_totals['month_year'] = monthly_totals['month_year'].astype(str)
    monthly_totals.fillna(0, inplace=True)
    
    monthly_totals['income'] = monthly_totals.get('income', 0)
    monthly_totals['expense'] = monthly_totals.get('expense', 0)
    monthly_totals['savings'] = monthly_totals['income'] - monthly_totals['expense']
    
    return monthly_totals

def calculate_budget_vs_actual(expenses, budgets):
    """Compare actual spending against budgets with timezone handling"""
    expense_df = transactions_to_dataframe(expenses)
    budget_df = pd.DataFrame(budgets)
    
    if expense_df.empty or budget_df.empty:
        return pd.DataFrame()
    
    expense_df['month'] = expense_df['date'].dt.month
    expense_df['year'] = expense_df['date'].dt.year
    
    actual_spending = expense_df.groupby(['year', 'month', 'category'])['amount'].sum().reset_index()
    
    budget_df['month'] = budget_df['month'].astype(int)
    budget_df['year'] = budget_df['year'].astype(int)
    
    comparison = pd.merge(
        budget_df,
        actual_spending,
        on=['year', 'month', 'category'],
        how='left',
        suffixes=('_budget', '_actual')
    )
    
    comparison['amount_actual'] = comparison['amount_actual'].fillna(0)
    comparison['difference'] = comparison['amount_budget'] - comparison['amount_actual']
    comparison['percentage'] = (comparison['amount_actual'] / comparison['amount_budget']) * 100
    
    return comparison

def plot_category_spending(expenses_df):
    """Create a pie chart of spending by category"""
    if expenses_df.empty:
        return None
    
    category_summary = calculate_summary(expenses_df)
    fig = px.pie(
        category_summary.reset_index(),
        names='category',
        values='Total Amount',
        title='Spending by Category',
        hole=0.3
    )
    return fig

def plot_monthly_trends(monthly_totals):
    """Create a line chart of monthly trends"""
    if monthly_totals.empty:
        return None
    
    fig = px.line(
        monthly_totals,
        x='month_year',
        y=['income', 'expense', 'savings'],
        title='Monthly Income vs Expenses',
        labels={'value': 'Amount', 'month_year': 'Month', 'variable': 'Type'},
        color_discrete_map={
            'income': 'green',
            'expense': 'red',
            'savings': 'blue'
        }
    )
    return fig

def plot_budget_vs_actual(comparison_df):
    """Create a budget vs actual comparison chart"""
    if comparison_df.empty:
        return None
    
    comparison_df['month_year'] = comparison_df['month'].astype(str) + '/' + comparison_df['year'].astype(str)
    
    fig = px.bar(
        comparison_df,
        x='month_year',
        y=['amount_budget', 'amount_actual'],
        barmode='group',
        color_discrete_map={
            'amount_budget': 'blue', 
            'amount_actual': 'red'
        },
        title='Budget vs Actual Spending',
        labels={
            'value': 'Amount',
            'month_year': 'Month/Year',
            'variable': 'Type'
        }
    )
    return fig