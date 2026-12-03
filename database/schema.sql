CREATE DATABASE IF NOT EXISTS ego_sales_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ego_sales_db;

-- 1. Roles de usuario (Control de acceso)
CREATE TABLE roles (
    id_rol INT AUTO_INCREMENT PRIMARY KEY,
    nombre_rol VARCHAR(30) NOT NULL UNIQUE
);

INSERT INTO roles (id_rol, nombre_rol) VALUES (1, 'Lider'), (2, 'Integrante');

-- 2. Usuarios del equipo
CREATE TABLE usuarios (
    id_usuario INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(80) NOT NULL,
    empleado_num VARCHAR(20) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    id_rol INT NOT NULL,
    activo TINYINT(1) DEFAULT 1,
    FOREIGN KEY (id_rol) REFERENCES roles(id_rol)
);

-- 3. Concursos (Con fecha_fin para el contador del ultimo mes)
CREATE TABLE concursos (
    id_concurso INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(100) NOT NULL,
    producto_meta VARCHAR(80) NOT NULL,
    precio_promo DECIMAL(8,2) NOT NULL,
    recompensa_semanal VARCHAR(150) NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    estado ENUM('Activo', 'Finalizado') DEFAULT 'Activo'
);

-- 4. Jornadas diarias (Asistencia para tasa de conversion)
CREATE TABLE jornadas (
    id_jornada INT AUTO_INCREMENT PRIMARY KEY,
    id_concurso INT NOT NULL,
    fecha DATE NOT NULL,
    asistencia_total INT NOT NULL DEFAULT 1,
    UNIQUE KEY uk_concurso_fecha (id_concurso, fecha),
    FOREIGN KEY (id_concurso) REFERENCES concursos(id_concurso) ON DELETE CASCADE
);

-- 5. Ventas por integrante en cada jornada
CREATE TABLE registros_venta (
    id_registro INT AUTO_INCREMENT PRIMARY KEY,
    id_jornada INT NOT NULL,
    id_usuario INT NOT NULL,
    cantidad_vendida INT NOT NULL DEFAULT 0,
    FOREIGN KEY (id_jornada) REFERENCES jornadas(id_jornada) ON DELETE CASCADE,
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario) ON DELETE CASCADE
);

-- 6. Historial de ganadores semanales
CREATE TABLE recompensas_semanales (
    id_recompensa INT AUTO_INCREMENT PRIMARY KEY,
    id_concurso INT NOT NULL,
    etiqueta_semana VARCHAR(50) NOT NULL,
    id_usuario_ganador INT NOT NULL,
    ventas_semana INT NOT NULL,
    premio_otorgado VARCHAR(150) NOT NULL,
    fecha_cierre TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (id_concurso) REFERENCES concursos(id_concurso),
    FOREIGN KEY (id_usuario_ganador) REFERENCES usuarios(id_usuario)
);

-- Concurso activo (Recta final: Diciembre 2026)
INSERT INTO concursos (titulo, producto_meta, precio_promo, recompensa_semanal, fecha_inicio, fecha_fin, estado)
VALUES ('Copa Granel - Recta Final', 'Vaso Dulce a Granel', 59.00, 'Combo Cine + Reconocimiento Semanal', '2026-12-01', '2026-12-31', 'Activo');