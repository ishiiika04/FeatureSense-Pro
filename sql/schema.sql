CREATE DATABASE IF NOT EXISTS featuresense;
USE featuresense;

CREATE TABLE IF NOT EXISTS app_users (
    user_id VARCHAR(100) PRIMARY KEY,
    registration_date DATE NULL,
    user_type VARCHAR(50) NULL
);

CREATE TABLE IF NOT EXISTS product_features (
    feature_id INT AUTO_INCREMENT PRIMARY KEY,
    feature_name VARCHAR(150) NOT NULL UNIQUE,
    feature_category VARCHAR(100) NULL
);

CREATE TABLE IF NOT EXISTS user_activity (
    activity_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    feature_id INT NOT NULL,
    event_date DATETIME NOT NULL,
    session_id VARCHAR(100) NULL,
    event_type VARCHAR(100) NULL,
    usage_count INT NOT NULL DEFAULT 1,
    retained_30d BOOLEAN NULL,
    CONSTRAINT fk_activity_user FOREIGN KEY (user_id) REFERENCES app_users(user_id),
    CONSTRAINT fk_activity_feature FOREIGN KEY (feature_id) REFERENCES product_features(feature_id),
    INDEX idx_activity_date (event_date),
    INDEX idx_activity_user (user_id),
    INDEX idx_activity_feature (feature_id)
);

-- Example query: feature adoption within the activity table
SELECT
    f.feature_name,
    COUNT(DISTINCT a.user_id) AS unique_users,
    COUNT(*) AS activity_records,
    SUM(a.usage_count) AS total_usage
FROM user_activity a
JOIN product_features f ON a.feature_id = f.feature_id
GROUP BY f.feature_name
ORDER BY unique_users DESC;
