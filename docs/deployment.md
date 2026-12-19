# Развёртывание в Kubernetes

## Состав

- `infra/k8s/kind` — конфиг локального кластера kind: host-порты `80/443` пробрасываются на NodePort `30080/30443` ingress-nginx.
- `infra/k8s/argocd` — app-of-apps: root application, AppProject и дочерние Application.
- `infra/k8s/platform` — PostgreSQL через CloudNativePG, Kafka через Strimzi (API v1), Redis, Mailpit и объекты мониторинга. Имена топиков: `nezanyato.<service>.events.v1`.
- `infra/k8s/base` — Deployment, Service, Ingress и NetworkPolicy для приложений.
- `infra/k8s/overlays/local` — local overlay с `imagePullPolicy: IfNotPresent` и доступом к API по HTTP.
- `infra/k8s/scripts/create-secrets.sh` — создание Kubernetes Secret из локального `.env`.

Секреты не хранятся в Git. В репозитории есть только имена ключей и ссылки на Secret.

## Образы

Все образы собираются из Digest-pinned базовых образов:

- Python: `ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58`;
- Node builder: `node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070`;
- web runtime: `nginxinc/nginx-unprivileged:1.27-alpine@sha256:65e3e85dbaed8ba248841d9d58a899b6197106c23cb0ff1a132b7bfe0547e4c0`.

Контейнеры запускаются под непривилегированными пользователями:

- Python-сервисы: UID/GID `10001`;
- web: UID/GID `101`.

Все Deployment получают `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` и `seccompProfile: RuntimeDefault`. Для временных файлов монтируется `emptyDir` в `/tmp`.

## Предварительные требования

- `kind`, Docker, `kubectl`, `helm`, `uv`.
- Операторы: ingress-nginx, CloudNativePG, Strimzi, kube-prometheus-stack. ArgoCD — опционально.

Репозитории Helm:

```bash
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add argo https://argoproj.github.io/argo-helm
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo add strimzi https://strimzi.io/charts/
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
```

Установка операторов:

```bash
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx --create-namespace \
  --set controller.kind=Deployment \
  --set-string controller.nodeSelector.ingress-ready=true \
  --set 'controller.tolerations[0].operator=Exists' \
  --set controller.admissionWebhooks.enabled=false \
  --set controller.service.type=NodePort \
  --set controller.service.nodePorts.http=30080 \
  --set controller.service.nodePorts.https=30443

helm upgrade --install cnpg cnpg/cloudnative-pg \
  --namespace cnpg-system --create-namespace

helm upgrade --install strimzi strimzi/strimzi-kafka-operator \
  --namespace strimzi-system --create-namespace \
  --set watchAnyNamespace=true

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  --set alertmanager.enabled=false \
  --set nodeExporter.enabled=false \
  --set prometheus.prometheusSpec.retention=6h \
  --set prometheus.prometheusSpec.resources.requests.cpu=100m \
  --set prometheus.prometheusSpec.resources.requests.memory=256Mi \
  --set grafana.resources.requests.cpu=50m \
  --set grafana.resources.requests.memory=128Mi
```

Важно: в kind ingress-nginx запускается обычным Deployment с NodePort, **без `hostNetwork`**. Если включить `hostNetwork`, источник трафика будет IP узла и не попадёт под `namespaceSelector` в `NetworkPolicy` (`kindnet` это учитывает), поэтому Ingress начнёт отвечать `504`.

## Важно

Не используйте `kubectl apply -f infra/k8s -R`. Каталог содержит `kustomization.yaml`, base-манифесты, overlay, ArgoCD-приложения и CRD-объекты. Рекурсивное применение создаст дубли ресурсов и попытается применить нересурсы.

Правильные варианты:

- через ArgoCD: применить только `project.yaml` и `root-app.yaml`;
- вручную: `kubectl apply -k infra/k8s/platform` и `kubectl apply -k infra/k8s/overlays/local` после создания namespace.

Ошибка `failed to download openapi` означает, что `kubectl` не может подключиться к API-серверу. Проверьте `kind get clusters` и `kubectl config current-context` — должен быть `kind-nezanyato`.

## Проверенный порядок для kind (Windows + WSL)

1. Поднимите кластер:

```bash
kind create cluster --config infra/k8s/kind/cluster.yaml
kubectl config current-context
```

2. Создайте секреты из `.env`:

```bash
bash infra/k8s/scripts/create-secrets.sh
```

3. Соберите образы:

```bash
docker build -f apps/auth/Dockerfile -t ghcr.io/dadjil/nezanyato/auth:develop .
docker build -f apps/catalog/Dockerfile -t ghcr.io/dadjil/nezanyato/catalog:develop .
docker build -f apps/booking/Dockerfile -t ghcr.io/dadjil/nezanyato/booking:develop .
docker build -f apps/notification/Dockerfile -t ghcr.io/dadjil/nezanyato/notification:develop .
docker build -f apps/web/Dockerfile -t ghcr.io/dadjil/nezanyato/web:develop .
```

4. Загрузите образы в kind. `docker save` не нужен — kind берёт образы напрямую из локального Docker daemon:

```bash
kind load docker-image ghcr.io/dadjil/nezanyato/auth:develop --name nezanyato
kind load docker-image ghcr.io/dadjil/nezanyato/catalog:develop --name nezanyato
kind load docker-image ghcr.io/dadjil/nezanyato/booking:develop --name nezanyato
kind load docker-image ghcr.io/dadjil/nezanyato/notification:develop --name nezanyato
kind load docker-image ghcr.io/dadjil/nezanyato/web:develop --name nezanyato
```

Локальный overlay принудительно ставит `imagePullPolicy: IfNotPresent`, поэтому поды используют загруженные образы, а не тянут их из GHCR.

5. Установите операторы — выполните блок команд из раздела «Предварительные требования». Strimzi должен видеть namespace `nezanyato` (`--set watchAnyNamespace=true`).

6. Примените platform и сервисы:

```bash
kubectl apply -k infra/k8s/platform
kubectl apply -k infra/k8s/overlays/local
```

7. Создайте seed-администратора (один раз после первого деплоя):

```bash
kubectl -n nezanyato exec deploy/auth -- auth-seed > /dev/null
```

8. Проверьте:

```bash
kubectl get pods -A
kubectl get clusters.postgresql.cnpg.io -n nezanyato
kubectl get kafka,kafkanodepool,kafkatopic -n nezanyato
kubectl get ingress -n nezanyato

curl -k https://nezanyato.local/api/auth/openapi.json
curl -k https://nezanyato.local/api/catalog/openapi.json
curl -k https://nezanyato.local/api/booking/openapi.json
curl -k https://nezanyato.local/api/notifications/openapi.json
curl -k https://nezanyato.local/
```

Все должны вернуть `200`. Для локального доступа добавьте в hosts `127.0.0.1 nezanyato.local`. TLS на Ingress не настроен, поэтому используйте `http://`, а не `https://`.

## Самые ходовые операции

```bash
# Статус
kubectl get pods -n nezanyato
kubectl get clusters.postgresql.cnpg.io -n nezanyato
kubectl get kafka -n nezanyato

# Логи
kubectl -n nezanyato logs deploy/auth --tail=100
kubectl -n nezanyato logs deploy/catalog --tail=100
kubectl -n nezanyato logs deploy/booking --tail=100
kubectl -n nezanyato logs deploy/notification --tail=100

# Перезапуск сервиса
kubectl -n nezanyato rollout restart deployment/auth

# Применить изменения манифестов
kubectl apply -k infra/k8s/platform
kubectl apply -k infra/k8s/overlays/local

# Пересобрать и загрузить образ сервиса в kind
docker build -f apps/auth/Dockerfile -t ghcr.io/dadjil/nezanyato/auth:develop .
kind load docker-image ghcr.io/dadjil/nezanyato/auth:develop --name nezanyato
kubectl -n nezanyato rollout restart deployment/auth
```

## Подготовка секретов

Скопируйте `.env.example` в `.env`, заполните реальные значения и выполните:

```bash
bash infra/k8s/scripts/create-secrets.sh
```

Скрипт создаёт:

- `nezanyato-secrets` с DSN сервисов, `JWT_SECRET` и seed-администратором;
- `<service>-db-credentials` для CloudNativePG;
- `nezanyato-postgres-superuser`.

## Установка ArgoCD app-of-apps

```bash
helm upgrade --install argocd argo/argo-cd --namespace argocd --create-namespace
kubectl apply -f infra/k8s/argocd/project.yaml
kubectl apply -f infra/k8s/argocd/root-app.yaml
```

Root application создаёт namespace `nezanyato` и разворачивает два дочерних приложения:

- `nezanyato-platform`;
- `nezanyato-services`.

Проверка:

```bash
kubectl get applications -n argocd
kubectl get pods -n nezanyato
kubectl get ingress -n nezanyato
```

В kind порты `80/443` уже проброшены на ingress-nginx (`NodePort 30080/30443`), поэтому дополнительный tunnel не требуется.

## CI/CD

GitHub Actions (`ci.yml`) на `push` в `develop`/`main` и на теги `v*`:

1. Проверяет Python: `ruff`, `mypy`, `pytest`.
2. Проверяет frontend: `typecheck`, `lint`, `build`.
3. Собирает пять образов и публикует их в GHCR с тегами `github.sha` и имени ветки/тега.
4. Добавляет provenance и SBOM.

`security.yml` дополнительно запускает gitleaks, `pip-audit` и `npm audit`.

ArgoCD Image Updater настроен в Deployment-аннотациях и в Application `nezanyato-services`. Он обновляет образы на digest из GHCR и записывает изменение в ветку `develop`. ArgoCD затем синхронизирует кластер.

Для Image Updater нужны права записи в репозиторий. В локальном кластере можно использовать PAT, смонтированный в Secret `argocd-image-updater-git-creds` в namespace `argocd`. Публичный GHCR не требует отдельного pull secret.

## Проверка после деплоя

```bash
curl -k https://nezanyato.local/api/auth/openapi.json
curl -k https://nezanyato.local/api/catalog/openapi.json
curl -k https://nezanyato.local/api/booking/openapi.json
curl -k https://nezanyato.local/api/notifications/openapi.json
curl -k https://nezanyato.local/
```

Внутренние health-check’ы `/healthz` и `/readyz` не выставлены через Ingress. При необходимости:

```bash
kubectl -n nezanyato port-forward svc/auth 8001:8001
curl http://localhost:8001/healthz
curl http://localhost:8001/readyz
```

Метрики доступны по `/metrics` каждого backend-сервиса. ServiceMonitor и PrometheusRule уже лежат в `infra/k8s/platform/monitoring.yaml`.

Swagger UI:

- `https://nezanyato.local/api/auth/docs`
- `https://nezanyato.local/api/catalog/docs`
- `https://nezanyato.local/api/booking/docs`
- `https://nezanyato.local/api/notifications/docs`

Если страница `/docs` белая, причина обычно в том, что браузер не может загрузить ассеты Swagger UI с `cdn.jsdelivr.net` (нет интернета/доступа к CDN). CSP сервисов уже разрешает `https://cdn.jsdelivr.net`. Для офлайн-демо можно показать JSON-спеку: `https://nezanyato.local/api/<service>/openapi.json`.

## Наблюдаемость (Prometheus + Grafana)

Мониторинг устанавливается Helm-чартом `kube-prometheus-stack` (см. инструкцию выше). ServiceMonitor и PrometheusRule уже лежат в `infra/k8s/platform/monitoring.yaml`.

Доступ к Grafana:

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80
```

Затем откройте `http://localhost:3000`. Логин — **username** `admin` (почта не используется), пароль по умолчанию — `prom-operator`. Администратор приложения из `.env` к Grafana отношения не имеет.

Если `localhost:3000` не открывается, port-forward не запущен — выполните команду выше ещё раз.

Если пароль не подходит (например, чарт сгенерировал случайный или после неудачных попыток вход временно заблокирован), сбросьте его и перезапустите Grafana:

```bash
kubectl -n monitoring exec deploy/kube-prometheus-stack-grafana -c grafana -- grafana cli admin reset-admin-password prom-operator
kubectl -n monitoring rollout restart deployment/kube-prometheus-stack-grafana
kubectl -n monitoring rollout status deployment/kube-prometheus-stack-grafana --timeout=300s
```

Рабочий дашборд: `infra/grafana-dashboards/nezanyato-overview.json`. Чтобы он появился в Grafana автоматически, примените его как ConfigMap с label sidecar'а:

```bash
kubectl -n monitoring create configmap nezanyato-overview \
  --from-file=nezanyato-overview.json=infra/grafana-dashboards/nezanyato-overview.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring label configmap nezanyato-overview grafana_dashboard=1 --overwrite
```

Метрики backend-сервисов: `http_requests_total`, `http_request_duration_seconds` и др. — доступны на `/metrics` каждого сервиса.

## Откат

```bash
kubectl argo rollouts undo deployment/auth -n nezanyato 2>/dev/null || \
  kubectl rollout undo deployment/auth -n nezanyato
```

Для отката конфигурации используйте previous revision в ArgoCD UI или:

```bash
argocd app history nezanyato-services
argocd app rollback nezanyato-services <revision>
```

## Устранение неполадок

- `ImagePullBackOff` в kind: убедитесь, что образ загружен командой `kind load docker-image <image> --name nezanyato`, и в overlay включён `imagePullPolicy: IfNotPresent`.
- Ingress отвечает `504`: проверьте, что ingress-nginx запущен без `hostNetwork` и слушает NodePort `30080/30443`. В kind `hostNetwork`-под не попадает под `namespaceSelector` NetworkPolicy, поэтому доступ к сервисам блокируется.
- Grafana долго остаётся `ContainerCreating`: образ `grafana/grafana` большой; дождитесь `3/3 Running` (`kubectl -n monitoring get pods -w`).
- CNPG/Strimzi/Kafka не поднимаются: проверьте, что операторы в `Running/Ready`, а Strimzi смотрит namespace `nezanyato` (`--set watchAnyNamespace=true`).
- Локальные рестарты подов: пересоздайте кластер `kind delete cluster --name nezanyato` и повторите проверенный порядок выше.
