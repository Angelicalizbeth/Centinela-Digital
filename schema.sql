-- Base de datos de Centinela Digital (instalación limpia y unificada)
CREATE DATABASE IF NOT EXISTS centinela_digital CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE centinela_digital;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS casos_por_tipo;
DROP TABLE IF EXISTS bitacora;
DROP TABLE IF EXISTS evidencias;
DROP TABLE IF EXISTS seguimiento;
DROP TABLE IF EXISTS ubicaciones;
DROP TABLE IF EXISTS contacto_emergencia;
DROP TABLE IF EXISTS reporte;
DROP TABLE IF EXISTS usuarios;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE usuarios (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(200) NOT NULL,
  correo VARCHAR(200) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  rol ENUM('alumno','orientador','admin') NOT NULL DEFAULT 'alumno',
  aprobado TINYINT(1) NOT NULL DEFAULT 1,
  fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE reporte (
  id INT AUTO_INCREMENT PRIMARY KEY,
  folio VARCHAR(20) NOT NULL UNIQUE,
  usuario_id INT NULL,
  nombre VARCHAR(200) NOT NULL,
  apellido_paterno VARCHAR(100) NULL,
  apellido_materno VARCHAR(100) NULL,
  edad INT NULL,
  sexo VARCHAR(30) NULL,
  telefono VARCHAR(30) NULL,
  correo_contacto VARCHAR(200) NULL,
  ocupacion VARCHAR(100) NULL,
  institucion VARCHAR(200) NOT NULL,
  tipo_violencia VARCHAR(100) NOT NULL,
  descripcion TEXT NOT NULL,
  nivel_violentometro TINYINT NULL,
  riesgo ENUM('Bajo','Medio','Alto') NOT NULL DEFAULT 'Bajo',
  estado ENUM('Pendiente','En proceso','Concluido') NOT NULL DEFAULT 'Pendiente',
  validado TINYINT(1) NOT NULL DEFAULT 0,
  leido TINYINT(1) NOT NULL DEFAULT 0,
  accion_tomada TINYINT(1) NOT NULL DEFAULT 0,
  canalizado TINYINT(1) NOT NULL DEFAULT 0,
  asignado_a INT NULL,
  fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL,
  FOREIGN KEY (asignado_a) REFERENCES usuarios(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE casos_por_tipo (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporte_id INT NOT NULL,
  folio VARCHAR(20) NOT NULL,
  tipo_violencia VARCHAR(100) NOT NULL,
  nombre_reportante VARCHAR(200) NOT NULL,
  institucion VARCHAR(200) NOT NULL,
  riesgo ENUM('Bajo','Medio','Alto') NOT NULL DEFAULT 'Bajo',
  estado ENUM('Pendiente','En proceso','Concluido') NOT NULL DEFAULT 'Pendiente',
  fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reporte_id) REFERENCES reporte(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE bitacora (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporte_id INT NOT NULL,
  usuario_id INT NULL,
  tipo ENUM('estado','nota','canalizacion','asignacion','cierre','validacion','aviso_usuario') NOT NULL,
  detalle TEXT NOT NULL,
  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reporte_id) REFERENCES reporte(id) ON DELETE CASCADE,
  FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE evidencias (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporte_id INT NULL,
  nombre_usuario VARCHAR(200) NOT NULL,
  descripcion TEXT NOT NULL,
  archivo VARCHAR(100) NULL,
  archivo_original VARCHAR(255) NULL,
  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reporte_id) REFERENCES reporte(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE seguimiento (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporte_id INT NULL,
  nombre_usuario VARCHAR(200) NOT NULL,
  estado_caso VARCHAR(50),
  continua_problema VARCHAR(20),
  apoyo_recibido VARCHAR(20),
  ayuda_necesaria TEXT,
  comentarios TEXT,
  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reporte_id) REFERENCES reporte(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE ubicaciones (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporte_id INT NULL,
  nombre_usuario VARCHAR(200) NOT NULL,
  ubicacion VARCHAR(300) NOT NULL,
  referencia TEXT,
  latitud DECIMAL(9,6) NULL,
  longitud DECIMAL(9,6) NULL,
  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reporte_id) REFERENCES reporte(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE contacto_emergencia (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nombre_usuario VARCHAR(200),
  nombre_contacto VARCHAR(200),
  parentesco VARCHAR(100),
  telefono VARCHAR(30),
  correo VARCHAR(200)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
