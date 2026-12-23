# Развёртывание в Kubernetes

Все повседневные операции выполняются готовыми скриптами из `infra/k8s/scripts`. Для каждой операции есть вариант для PowerShell (`.ps1`, Windows) и Bash (`.sh`, Linux/WSL).

## Готовые скрипты

| Скрипт | Назначение |
| --- | --- |
| `create-secrets.sh` | Создаёт Kubernetes Secret в namespace `nezanyato` из локального `.env`. |
| `rebuild_images.ps1` / `rebuild_images.sh` | Собирает образы `auth`, `catalog`, `booking`, `notification`, `web`, загружает их в kind и перезапускает workloads. |
| `redeploy.ps1` / `redeploy.sh` | Применяет `infra/k8s/platform` и `infra/k8s/overlays/local`, перезапускает deployment сервисов и ждёт готовности. |
| `port-forward.ps1` / `port-forward.sh` | Поднимает port-forward ingress (`8080:80`) и Grafana (`3000:80`). |
| `stop.ps1` / `stop.sh` | Останавливает port-forward и контейнер kind `nezanyato-control-plane`. |
| `start.ps1` / `start.sh` | Запускает kind-контейнер, ждёт API, ставит label `ingress-ready=true`, ждёт поды и запускает port-forward. |
| `get-grafana-creds.ps1` | Выводит логин и пароль Grafana из секрета `kube-prometheus-stack-grafana`. |

Секреты не хранятся в Git. В репозитории есть только имена ключей и ссылки на Secret.

## Состав манифестов

- `infra/k8s/kind` — конфиг локального кластера kind: host-порты `80/443` пробрасываются на NodePort `30080/30443` ingress-nginx, API-сервер на `6443`.
- `infra/k8s/argocd` — app-of-apps: root application, AppProject и дочерние Application.
- `infra/k8s/platform` — PostgreSQL через CloudNativePG, Kafka через Strimzi (API v1), Redis, Mailpit и объекты мониторинга. Имена топиков: `nezanyato.<service>.events.v1`.
- `infra/k8s/base` — Deployment, Service, Ingress и NetworkPolicy для приложений.
- `infra/k8s/overlays/local` — local overlay с `imagePullPolicy: IfNotPresent` и доступом к API по HTTP.
- `infra/k8s/base/network-policies.yaml` — правила доступа к API-серверу для CNPG и Strimzi (в локальном kind эндпоинт API после DNAT: `172.23.0.2:6443`).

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

- Docker, `kind`, `kubectl`, `helm`, PowerShell 7+ или Bash.
- Операторы: ingress-nginx, CloudNativePG, Strimzi, kube-prometheus-stack. ArgoCD — опционально.
- Локальный файл `.env`, заполненный по шаблону `.env.example`.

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

Важно:

- В kind ingress-nginx запускается обычным Deployment с NodePort, **без `hostNetwork`**. Если включить `hostNetwork`, источник трафика будет IP узла и не попадёт под `namespaceSelector` в `NetworkPolicy` (`kindnet` это учитывает), поэтому Ingress начнёт отвечать `504`.
- Узел kind должен иметь label `ingress-ready=true` (скрипт `start.ps1`/`start.sh` выставляет его автоматически, `cluster.yaml` задаёт его при создании кластера).
- Если кластер создан без host-портов `80/443` (на локальном стенде проброшен только API-сервер `6443`), доступ к сайту и Grafana обеспечивают скрипты `port-forward.ps1`/`port-forward.sh`.

## Первичная установка

1. Создайте кластер и проверьте контекст:

```bash
kind create cluster --config infra/k8s/kind/cluster.yaml
kubectl config use-context kind-nezanyato
```

2. Установите операторы из раздела «Предварительные требования».

3. Создайте секреты из `.env`:

```powershell
bash infra/k8s/scripts/create-secrets.sh
```

4. Соберите и загрузите образы в kind:

```powershell
.\infra\k8s\scripts\rebuild_images.ps1
```

Для Bash:

```bash
bash infra/k8s/scripts/rebuild_images.sh
```

Локальный overlay ставит `imagePullPolicy: IfNotPresent`, поэтому поды используют загруженные в kind образы, а не тянут их из GHCR.

5. Примените platform и сервисы:

```powershell
kubectl apply -k infra/k8s/platform
kubectl apply -k infra/k8s/overlays/local
```

Или после создания секретов и установки операторов выполните `redeploy.ps1` / `redeploy.sh`.

6. Создайте seed-администратора (один раз после первого деплоя и после пересоздания БД):

```bash
kubectl -n nezanyato exec deploy/auth -- auth-seed
```

Логин и пароль администратора берутся из `.env` (`SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`), в документацию они не попадают.

7. Поднимите доступ к сайту и Grafana:

```powershell
.\infra\k8s\scripts\port-forward.ps1
```

Для Bash: `bash infra/k8s/scripts/port-forward.sh`.

8. Добавьте в `C:\Windows\System32\drivers\etc\hosts` строку `127.0.0.1 nezanyato.local` (один раз).

## Ежедневные операции

| Задача | PowerShell | Bash |
| --- | --- | --- |
| Остановить стенд | `.\infra\k8s\scripts\stop.ps1` | `bash infra/k8s/scripts/stop.sh` |
| Запустить стенд заново | `.\infra\k8s\scripts\start.ps1` | `bash infra/k8s/scripts/start.sh` |
| Применить манифесты и перезапустить сервисы | `.\infra\k8s\scripts\redeploy.ps1` | `bash infra/k8s/scripts/redeploy.sh` |
| Пересобрать образы после изменений кода | `.\infra\k8s\scripts\rebuild_images.ps1` | `bash infra/k8s/scripts/rebuild_images.sh` |
| Поднять port-forward | `.\infra\k8s\scripts\port-forward.ps1` | `bash infra/k8s/scripts/port-forward.sh` |

`stop` сохраняет состояние кластера (контейнер останавливается, данные сохраняются). `start` запускает его, ждёт готовность подов и поднимает port-forward.

Не используйте `kubectl apply -f infra/k8s -R`. Каталог содержит `kustomization.yaml`, base-манифесты, overlay, ArgoCD-приложения и CRD-объекты. Рекурсивное применение создаст дубли ресурсов и попытается применить нересурсы.

Ошибка `failed to download openapi` означает, что `kubectl` не может подключиться к API-серверу. Проверьте `kind get clusters` и `kubectl config current-context` — должен быть `kind-nezanyato`.

## Доступ к сервисам

При запущенном `port-forward.ps1` / `port-forward.sh`:

- Сайт: `http://nezanyato.local:8080/` (обязательно host `nezanyato.local`, при `localhost` Ingress вернёт `404`).
- Бронирования: `http://nezanyato.local:8080/bookings`.
- Grafana: `http://127.0.0.1:3000/`.
- Swagger UI: `http://nezanyato.local:8080/api/auth/docs`, `/api/catalog/docs`, `/api/booking/docs`, `/api/notifications/docs`.
- OpenAPI JSON: `http://nezanyato.local:8080/api/<service>/openapi.json`.

Если кластер создан по `infra/k8s/kind/cluster.yaml` с проброшенными host-портами `80/443`, сайт доступен напрямую на `http://nezanyato.local/` (TLS на Ingress не настроен, используйте `http://`).

Внутренние health-check'ы `/healthz` и `/readyz` не выставлены через Ingress. При необходимости:

```bash
kubectl -n nezanyato port-forward svc/auth 8001:8001
curl http://localhost:8001/healthz
curl http://localhost:8001/readyz
```

Если страница `/docs` белая, причина обычно в том, что браузер не может загрузить ассеты Swagger UI с `cdn.jsdelivr.net` (нет интернета/доступа к CDN). CSP сервисов разрешает `https://cdn.jsdelivr.net`. Для офлайн-демо можно показать JSON-спеку: `http://nezanyato.local:8080/api/<service>/openapi.json`.

## Подготовка секретов

Скопируйте `.env.example` в `.env`, заполните реальные значения и выполните:

```bash
bash infra/k8s/scripts/create-secrets.sh
```

Скрипт создаёт:

- `nezanyato-secrets` с DSN сервисов, `JWT_SECRET` и seed-администратором;
- `<service>-db-credentials` для CloudNativePG;
- `nezanyato-postgres-superuser`.

## Наблюдаемость (Prometheus + Grafana)

Мониторинг устанавливается Helm-чартом `kube-prometheus-stack` (см. инструкцию выше). ServiceMonitor и PrometheusRule лежат в `infra/k8s/platform/monitoring.yaml`.

Доступ к Grafana поднимается скриптом `port-forward.ps1` / `port-forward.sh` на `http://127.0.0.1:3000/`.

Логин и пароль Grafana хранятся в секрете `kube-prometheus-stack-grafana` (namespace `monitoring`, ключи `admin-user` и `admin-password`). В Windows можно выполнить `.\infra\k8s\scripts\get-grafana-creds.ps1`. Администратор приложения из `.env` к Grafana отношения не имеет.

Рабочий дашборд: `infra/grafana-dashboards/nezanyato-overview.json`. Чтобы он появился в Grafana автоматически, примените его как ConfigMap с label sidecar'а:

```bash
kubectl -n monitoring create configmap nezanyato-overview \
  --from-file=nezanyato-overview.json=infra/grafana-dashboards/nezanyato-overview.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring label configmap nezanyato-overview grafana_dashboard=1 --overwrite
```

Метрики backend-сервисов: `http_requests_total`, `http_request_duration_seconds` и др. — доступны на `/metrics` каждого сервиса.

Если `127.0.0.1:3000` не открывается, проверьте, что под Grafana в `Running` (`kubectl -n monitoring get pods`), и повторно запустите `port-forward.ps1`.

## Установка ArgoCD app-of-apps (опционально)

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

ArgoCD берёт манифесты из ветки `develop` репозитория `https://github.com/dadjil/NeZanyato-Course.git`, поэтому локальные незакоммиченные изменения она не задеплоит. Для локальной разработки используйте скрипты из `infra/k8s/scripts`.

Логин ArgoCD по умолчанию — `admin`; начальный пароль хранится в секрете `argocd-initial-admin-secret` (namespace `argocd`, ключ `password`), если он не был изменён. Для CLI с port-forward `kubectl -n argocd port-forward svc/argocd-server 8081:443` адрес сервера: `localhost:8081`.

## CI/CD

GitHub Actions (`ci.yml`) на `push` в `develop`/`main` и на теги `v*`:

1. Проверяет Python: `ruff`, `mypy`, `pytest`.
2. Проверяет frontend: `typecheck`, `lint`, `build`.
3. Собирает пять образов и публикует их в GHCR с тегами `github.sha` и имени ветки/тега.
4. Добавляет provenance и SBOM.

`security.yml` дополнительно запускает gitleaks, `pip-audit` и `npm audit`.

ArgoCD Image Updater настроен в Deployment-аннотациях и в Application `nezanyato-services`. Он обновляет образы на digest из GHCR и записывает изменение в ветку `develop`. ArgoCD затем синхронизирует кластер.

Для Image Updater нужны права записи в репозиторий. В локальном кластере можно использовать PAT, смонтированный в Secret `argocd-image-updater-git-creds` в namespace `argocd`. Публичный GHCR не требует отдельного pull secret.

## Откат

```powershell
kubectl -n nezanyato rollout undo deployment/auth
```

Для отката конфигурации используйте previous revision в ArgoCD UI или:

```bash
argocd app history nezanyato-services
argocd app rollback nezanyato-services <revision>
```

## Устранение неполадок

- `ImagePullBackOff` в kind: убедитесь, что образ загружен скриптом `rebuild_images.ps1`/`rebuild_images.sh` (или `kind load docker-image <image> --name nezanyato`), и в overlay включён `imagePullPolicy: IfNotPresent`.
- Ingress отвечает `504`: проверьте, что ingress-nginx запущен без `hostNetwork`, слушает NodePort `30080/30443`, а у узла есть label `ingress-ready=true`.
- Ingress отвечает `404` по `localhost:8080`: используйте `http://nezanyato.local:8080/` и проверьте строку `127.0.0.1 nezanyato.local` в hosts.
- Grafana долго остаётся `ContainerCreating`: образ `grafana/grafana` большой; дождитесь `3/3 Running` (`kubectl -n monitoring get pods -w`).
- CNPG/Strimzi/Kafka не поднимаются: проверьте, что операторы в `Running/Ready`, что Strimzi смотрит namespace `nezanyato` (`--set watchAnyNamespace=true`), и что ACTIVE-правила egress к API-серверу в `network-policies.yaml` соответствуют адресу API в вашем kind.
- После пересоздания БД не работает вход администратора: выполните `kubectl -n nezanyato exec deploy/auth -- auth-seed`.
- Локальные рестарты подов: пересоздайте кластер `kind delete cluster --name nezanyato` и повторите первичную установку.
