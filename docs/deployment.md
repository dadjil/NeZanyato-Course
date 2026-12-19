# Развёртывание в Kubernetes

## Состав

- `infra/k8s/argocd` — app-of-apps: root application, AppProject и дочерние Application.
- `infra/k8s/platform` — PostgreSQL через CloudNativePG, Kafka через Strimzi (API v1), Redis, Mailpit и объекты мониторинга. Имена топиков: `nezanyato.<service>.events.v1`.
- `infra/k8s/base` — Deployment, Service, Ingress и NetworkPolicy для приложений.
- `infra/k8s/overlays/local` — local overlay с HTTP-cookie и доступом к API без TLS.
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

- Kubernetes кластер, например `kind`.
- `kubectl`, `helm`, `uv`.
- Установленные операторы:
  - ingress-nginx;
  - ArgoCD;
  - CloudNativePG;
  - Strimzi;
  - kube-prometheus-stack.

Пример установки операторов:

```bash
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add argo https://argoproj.github.io/argo-helm
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo add strimzi https://strimzi.io/charts/
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx --create-namespace

helm upgrade --install argocd argo/argo-cd \
  --namespace argocd --create-namespace

helm upgrade --install cnpg cnpg/cloudnative-pg \
  --namespace cnpg-system --create-namespace

helm upgrade --install strimzi strimzi/strimzi-kafka-operator \
  --namespace strimzi-system --create-namespace \
  --set watchNamespaces='{nezanyato}'

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace
```

## Важно

Не используйте `kubectl apply -f infra/k8s -R`. Каталог содержит `kustomization.yaml`, base-манифесты, overlay, ArgoCD-приложения и CRD-объекты. Рекурсивное применение создаст дубли ресурсов и попытается применить нересурсы.

Правильные варианты:

- через ArgoCD: применить только `project.yaml` и `root-app.yaml`;
- вручную: `kubectl apply -k infra/k8s/platform` и `kubectl apply -k infra/k8s/overlays/local` после создания namespace.

Ошибка `failed to download openapi` означает, что `kubectl` не может подключиться к API серверу кластера. Для minikube сначала выполните `minikube start`.

## Проверенный порядок для Minikube (Windows + WSL)

1. Поднимите кластер:

```bash
minikube start --driver=docker --profile=nezanyato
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

4. Загрузите образы в Minikube. Для каждого сервиса:

```bash
docker save -o <service>.tar ghcr.io/dadjil/nezanyato/<service>:develop
minikube -p nezanyato image load --daemon=true ghcr.io/dadjil/nezanyato/<service>:develop
```

Локальный overlay принудительно ставит `imagePullPolicy: IfNotPresent`, поэтому поды будут использовать образы из Minikube, а не пытаться скачать их из GHCR.

5. Установите операторы (Strimzi должен видеть namespace `nezanyato`):

```bash
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add argo https://argoproj.github.io/argo-helm
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo add strimzi https://strimzi.io/charts/
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace
helm upgrade --install argocd argo/argo-cd -n argocd --create-namespace
helm upgrade --install cnpg cnpg/cloudnative-pg -n cnpg-system --create-namespace
helm upgrade --install strimzi strimzi/strimzi-kafka-operator -n strimzi-system --create-namespace --set watchAnyNamespace=true
helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack -n monitoring --create-namespace
```

6. Примените platform и сервисы:

```bash
kubectl apply -k infra/k8s/platform
kubectl apply -k infra/k8s/overlays/local
```

7. Проверьте:

```bash
kubectl get pods -A
kubectl get clusters.postgresql.cnpg.io -n nezanyato
kubectl get kafka,kafkanodepool,kafkatopic -n nezanyato
kubectl get ingress -n nezanyato
curl -k https://nezanyato.local/api/auth/healthz
curl -k https://nezanyato.local/api/catalog/healthz
curl -k https://nezanyato.local/api/booking/healthz
curl -k https://nezanyato.local/api/notifications/healthz
```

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

# Пересобрать и загрузить образ сервиса в Minikube
docker build -f apps/auth/Dockerfile -t ghcr.io/dadjil/nezanyato/auth:develop .
docker save -o /tmp/auth.tar ghcr.io/dadjil/nezanyato/auth:develop
minikube -p nezanyato image load --daemon=true ghcr.io/dadjil/nezanyato/auth:develop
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

Для локального доступа добавьте в hosts:

```text
127.0.0.1 nezanyato.local
```

Если кластер `kind` без port-forward, используйте ingress на `localhost` или настроенный LoadBalancer.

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
curl -k https://nezanyato.local/api/auth/healthz
curl -k https://nezanyato.local/api/catalog/healthz
curl -k https://nezanyato.local/api/booking/healthz
curl -k https://nezanyato.local/api/notifications/healthz
```

Метрики доступны по `/metrics` каждого backend-сервиса. ServiceMonitor и PrometheusRule уже лежат в `infra/k8s/platform/monitoring.yaml`.

## Наблюдаемость (Prometheus + Grafana)

Мониторинг устанавливается Helm-чартом `kube-prometheus-stack` (см. инструкцию выше). ServiceMonitor и PrometheusRule уже лежат в `infra/k8s/platform/monitoring.yaml`.

Доступ к Grafana для Minikube:

```bash
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80
```

Затем откройте `http://localhost:3000` (логин/пароль по умолчанию — `admin` / `prom-operator`).

Альтернатива через Minikube:

```bash
minikube -p nezanyato service kube-prometheus-stack-grafana -n monitoring
```

Рабочий дашборд проекта: `infra/grafana-dashboards/nezanyato-overview.json`. Его можно импортировать в Grafana (Dashboard → Import) или применить как ConfigMap.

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

- ImagePullBackOff в локальном Minikube: убедитесь, что образ загружен (minikube -p nezanyato image load ...) и в overlay включён imagePullPolicy: IfNotPresent.
- CNPG/Strimzi/Kafka не поднимаются: проверьте, что операторы установлены и pod'ы операторов в Running/Ready.
- На некоторых локальных Minikube-окружениях probe операторов могут падать по таймауту/connection refused. Временный локальный workaround: удалить liveness/readiness/startupProbe у проблемного Deployment и дождаться rollout (только для локальной отладки).
- Kafka CR не создаёт pod'ы: проверьте, что Strimzi operator смотрит namespace 
ezanyato (--set watchAnyNamespace=true) и что версия Kafka поддерживается оператором.

