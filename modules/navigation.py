"""
ReviewLens Navigation Configuration and Taxonomies.
Defines grouped navigation hierarchies:
  - WORKSPACE: Home discovery, review intelligence, and live diagnostic lab.
  - COMPARE: Side-by-side product comparisons and preference matchmaker.
  - SHOP: Curated electronics categories, all products, and product details.
  - RESEARCH: Model evaluation, methodology, data ingestion, and original dashboard.
"""

from typing import Dict, List

NAV_GROUPS: Dict[str, List[str]] = {
    "WORKSPACE": [
        "🏠 Product Explorer & Storefront",
        "🔍 Review Intelligence",
        "🧪 Live Review Analyzer",
        "💾 Saved Analyses",
    ],
    "COMPARE": [
        "⚔️ Product Comparison",
        "🎯 Smart Recommendations",
    ],
    "SHOP": [
        "📱 Smartphones",
        "💻 Laptops",
        "🎧 Headphones",
        "📷 Cameras",
        "🛍️ All Products",
        "📦 Product Details",
    ],
    "RESEARCH": [
        "📈 Model Evaluation & Benchmarks",
        "📖 Methodology & Transparency",
        "📂 Data Ingestion & Validator",
        "📊 Original Analytics Dashboard",
    ],
}

# Dedicated utility views accessible via top bar / bottom sidebar card
UTILITY_NAV_VIEWS: List[str] = [
    "📲 Install App",
]

# Flattened list of all valid navigation views
ALL_NAV_VIEWS: List[str] = [view for group_views in NAV_GROUPS.values() for view in group_views] + UTILITY_NAV_VIEWS


def get_group_for_view(view_name: str) -> str:
    """Return the name of the navigation group for a given view."""
    normalized = "🏠 Product Explorer & Storefront" if view_name == "🏠 Home / Discovery" else view_name
    for group_name, views in NAV_GROUPS.items():
        if normalized in views:
            return group_name
    return "WORKSPACE"
