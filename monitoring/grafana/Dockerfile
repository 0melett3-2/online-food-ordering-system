# Đóng gói datasource và dashboard vào image. Dashboard để ở /etc/grafana/dashboards (không để dưới
# /var/lib/grafana vì thư mục đó là volume dữ liệu, nội dung image sẽ không cập nhật được vào volume cũ).
FROM grafana/grafana:12.0.0
COPY provisioning /etc/grafana/provisioning
COPY dashboards /etc/grafana/dashboards
