#include <KConfig>
#include <KConfigGroup>
#include <QCoreApplication>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusPendingReply>
#include <QDBusServiceWatcher>
#include <QFileInfo>
#include <QFileSystemWatcher>
#include <QProperty>
#include <QProcess>
#include <QDir>
#include <QQmlEngine>
#include <QQmlExtensionPlugin>
#include <QStandardPaths>
#include <QTimer>

class EasyEffects : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QString inputPreset READ default BINDABLE inputBinding)
    Q_PROPERTY(QString outputPreset READ default BINDABLE outputBinding)

    QProperty<QString> input, output;
    QBindable<QString> inputBinding() { return &input; }
    QBindable<QString> outputBinding() { return &output; }
    QFileSystemWatcher watcher;
    QTimer debounce;
    const QString file = QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
                         + QStringLiteral("/easyeffects/db/easyeffectsrc");

public:
    EasyEffects()
    {
        debounce.setSingleShot(true);
        debounce.setInterval(75);
        connect(&debounce, &QTimer::timeout, this, &EasyEffects::refresh);
        connect(&watcher, &QFileSystemWatcher::directoryChanged, this, [this] { debounce.start(); });
        connect(&watcher, &QFileSystemWatcher::fileChanged, this, [this] { debounce.start(); });
        refresh();
    }

    Q_INVOKABLE void selectPreset(const QString &key)
    {
        const auto helper = QDir::homePath() + QStringLiteral("/.local/bin/ee-profile");
        if (!QProcess::startDetached(helper, {key}))
            qWarning() << "Cannot launch" << helper;
    }

    Q_INVOKABLE void openApp()
    {
        if (!QProcess::startDetached(QStringLiteral("easyeffects"), {}))
            qWarning() << "Cannot launch EasyEffects";
    }

    Q_INVOKABLE void refresh()
    {
        // Atomic saves replace the inode. Follow the closest existing parent
        // even when EasyEffects has not created its configuration yet.
        QString dir = QFileInfo(file).absolutePath();
        while (!QFileInfo::exists(dir) && dir != QStringLiteral("/"))
            dir = QFileInfo(dir).absolutePath();
        const auto dirs = watcher.directories();
        if (!dirs.contains(dir)) {
            if (!dirs.isEmpty())
                watcher.removePaths(dirs);
            if (!watcher.addPath(dir))
                qWarning() << "Cannot watch EasyEffects directory" << dir;
        }
        if (QFileInfo::exists(file) && !watcher.files().contains(file) && !watcher.addPath(file))
            qWarning() << "Cannot watch" << file;

        KConfig config(file, KConfig::SimpleConfig);
        const auto presets = config.group("Presets");
        QScopedPropertyUpdateGroup batch;
        input = presets.readEntry("lastLoadedInputPreset", QString());
        output = presets.readEntry("lastLoadedOutputPreset", QString());
    }
};

// Keep the D-Bus names, typed bindings and disconnected defaults together.
#define BEACON_FIELDS(X) \
    X(bool, online, Connected, false) \
    X(int, layerIndex, LayerIndex, -1) \
    X(QString, rawLayerName, LayerName, QString()) \
    X(bool, shift, Shift, false) \
    X(bool, ctrl, Ctrl, false) \
    X(bool, alt, Alt, false) \
    X(bool, gui, Gui, false) \
    X(int, batteryLeft, BatteryLeft, -1) \
    X(int, batteryRight, BatteryRight, -1) \
    X(QString, linkContext, LinkContext, QStringLiteral("unknown")) \
    X(int, profile, Profile, 0) \
    X(int, profileMax, ProfileMax, 0) \
    X(bool, profileOpen, ProfileOpen, false) \
    X(QString, output, Output, QStringLiteral("unknown")) \
    X(bool, splitLeft, SplitLeftOnline, false) \
    X(bool, splitRight, SplitRightOnline, false) \
    X(bool, chargingLeft, ChargingLeft, false) \
    X(bool, chargingRight, ChargingRight, false) \
    X(QString, deviceName, DeviceName, QString())

class KeyBeacon : public QObject
{
    Q_OBJECT
#define FIELD(type, name, key, fallback) \
    Q_PROPERTY(type name READ default BINDABLE name##Binding) \
    QProperty<type> name{fallback}; \
    QBindable<type> name##Binding() { return &name; }
    BEACON_FIELDS(FIELD)
#undef FIELD

    const QString service = QStringLiteral("org.bek.KeyBeacon");
    const QString path = QStringLiteral("/org/bek/KeyBeacon");
    const QString properties = QStringLiteral("org.freedesktop.DBus.Properties");
    QDBusConnection bus = QDBusConnection::sessionBus();
    QDBusServiceWatcher owners{service, bus, QDBusServiceWatcher::WatchForOwnerChange};
    quint64 generation = 0;

    void apply(const QVariantMap &values, bool reset)
    {
        QScopedPropertyUpdateGroup batch;
#define UPDATE(type, name, key, fallback) \
        if (const auto it = values.constFind(QStringLiteral(#key)); it != values.cend()) \
            name = it->value<type>(); \
        else if (reset) \
            name = fallback;
        BEACON_FIELDS(UPDATE)
#undef UPDATE
    }

    void sync()
    {
        auto call = QDBusMessage::createMethodCall(service, path, properties, QStringLiteral("GetAll"));
        call << service;
        auto *pending = new QDBusPendingCallWatcher(bus.asyncCall(call), this);
        connect(pending, &QDBusPendingCallWatcher::finished, this, [this, id = ++generation, pending] {
            QDBusPendingReply<QVariantMap> reply = *pending;
            pending->deleteLater();
            if (id != generation)
                return;
            if (reply.isValid())
                apply(reply.value(), true);
            else if (reply.error().type() != QDBusError::ServiceUnknown)
                qWarning() << "KeyBeacon GetAll:" << reply.error();
        });
    }

private slots:
    void changed(const QString &iface, const QVariantMap &delta, const QStringList &invalid)
    {
        if (iface != service)
            return;
        apply(delta, false);
        if (!invalid.isEmpty())
            sync();
    }

public:
    KeyBeacon()
    {
        connect(&owners, &QDBusServiceWatcher::serviceOwnerChanged, this,
                [this](const QString &, const QString &, const QString &owner) {
            ++generation;
            apply({}, true);
            if (!owner.isEmpty())
                sync();
        });
        if (!bus.connect(service, path, properties, QStringLiteral("PropertiesChanged"),
                         this, SLOT(changed(QString,QVariantMap,QStringList))))
            qWarning() << "KeyBeacon subscription:" << bus.lastError();
        sync();
    }
};

class DesktopPlugin : public QQmlExtensionPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)

    template<class T>
    static QObject *shared(QQmlEngine *engine, QJSEngine *)
    {
        // Plasma can use separate engines for panel and desktop applets.
        if (engine->thread() != qApp->thread())
            return nullptr;
        static T *instance = [] {
            auto *object = new T;
            object->setParent(qApp);
            QQmlEngine::setObjectOwnership(object, QQmlEngine::CppOwnership);
            return object;
        }();
        return instance;
    }

public:
    void registerTypes(const char *uri) override
    {
        qmlRegisterSingletonType<KeyBeacon>(uri, 1, 0, "KeyBeacon", shared<KeyBeacon>);
        qmlRegisterSingletonType<EasyEffects>(uri, 1, 0, "EasyEffects", shared<EasyEffects>);
    }
};

#include "desktop.moc"
