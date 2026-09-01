"""Approved SQL queries used to validate analytical business behavior."""

from typing import Final

REFERENCE_QUERIES: Final[dict[str, str]] = {
    "official_review_metric_snapshot": """
        SELECT
            COUNT(*)::BIGINT AS review_count,
            COUNT(DISTINCT user_id)::BIGINT AS unique_reviewer_count,
            AVG(rating)::DOUBLE AS average_rating,
            COUNT(*) FILTER (WHERE is_negative_review)::BIGINT
                AS negative_review_count,
            AVG(is_negative_review::INTEGER)::DOUBLE AS negative_review_rate,
            COUNT(*) FILTER (WHERE is_positive_review)::BIGINT
                AS positive_review_count,
            AVG(is_positive_review::INTEGER)::DOUBLE AS positive_review_rate,
            COUNT(*) FILTER (WHERE verified_purchase)::BIGINT
                AS verified_purchase_count,
            AVG(verified_purchase::INTEGER)::DOUBLE AS verified_purchase_rate,
            COALESCE(SUM(helpful_vote_count), 0)::BIGINT AS helpful_vote_count
        FROM analytics_reviews
    """,
    "rating_distribution": """
        SELECT
            rating,
            COUNT(*)::BIGINT AS review_count,
            COUNT(*) / SUM(COUNT(*)) OVER ()::DOUBLE AS review_rate
        FROM analytics_reviews
        GROUP BY rating
        ORDER BY rating
    """,
    "annual_review_metrics": """
        SELECT
            review_year,
            COUNT(*)::BIGINT AS review_count,
            COUNT(DISTINCT user_id)::BIGINT AS unique_reviewer_count,
            AVG(rating)::DOUBLE AS average_rating,
            AVG(is_negative_review::INTEGER)::DOUBLE AS negative_review_rate,
            AVG(is_positive_review::INTEGER)::DOUBLE AS positive_review_rate
        FROM analytics_reviews
        GROUP BY review_year
        ORDER BY review_year
    """,
    "top_product_performance": """
        SELECT
            parent_asin,
            product_title,
            review_count,
            average_rating,
            negative_review_rate,
            positive_review_rate,
            helpful_vote_count
        FROM analytics_product_performance
        WHERE review_count > 0
        ORDER BY review_count DESC, parent_asin
        LIMIT 20
    """,
    "product_price_coverage": """
        SELECT
            COUNT(*)::BIGINT AS product_count,
            COUNT(price_amount)::BIGINT AS priced_product_count,
            AVG(price_amount)::DOUBLE AS average_product_price,
            MIN(price_amount)::DOUBLE AS minimum_product_price,
            MAX(price_amount)::DOUBLE AS maximum_product_price
        FROM analytics_products
    """,
    "monthly_review_trend": """
        SELECT
            review_year,
            review_month,
            review_count,
            average_rating,
            negative_review_rate,
            positive_review_rate
        FROM analytics_monthly_review_metrics
        ORDER BY review_year, review_month
    """,
}
